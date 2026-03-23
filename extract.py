#!/usr/bin/env python3
"""
Extract monster data from mhst3-tool.pages.dev JS bundle.
All data is embedded in the React SPA bundle - no page scraping needed.
"""

import re
import json
import urllib.request

BUNDLE_URL = "https://mhst3-tool.pages.dev/assets/index-jtXdPYWQ.js"
BUNDLE_CACHE = "/tmp/mhst3_bundle.js"
OUTPUT_FILE = "monsters.json"


# ---------------------------------------------------------------------------
# Fetch / cache the bundle
# ---------------------------------------------------------------------------

def get_bundle():
    try:
        with open(BUNDLE_CACHE, "r", encoding="utf-8") as f:
            print("Using cached bundle.")
            return f.read()
    except FileNotFoundError:
        pass
    print(f"Downloading bundle from {BUNDLE_URL} ...")
    req = urllib.request.Request(BUNDLE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp:
        content = resp.read().decode("utf-8")
    with open(BUNDLE_CACHE, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Bundle saved ({len(content):,} bytes).")
    return content


# ---------------------------------------------------------------------------
# JS -> Python value parser
# Handles backtick strings, !0/!1 booleans, nested objects/arrays.
# ---------------------------------------------------------------------------

def parse_js_value(s, pos=0):
    """Parse a JS value at position pos. Returns (python_value, new_pos)."""
    s = s.strip() if pos == 0 else s
    while pos < len(s) and s[pos] in " \t\n\r":
        pos += 1
    if pos >= len(s):
        return None, pos

    ch = s[pos]

    # Backtick string
    if ch == '`':
        return _parse_backtick(s, pos)

    # Double-quoted string
    if ch == '"':
        return _parse_dquote(s, pos)

    # Single-quoted string
    if ch == "'":
        return _parse_squote(s, pos)

    # Array
    if ch == '[':
        return _parse_array(s, pos)

    # Object
    if ch == '{':
        return _parse_object(s, pos)

    # Boolean / null / undefined
    if s[pos:pos+2] == '!0':
        return True, pos + 2
    if s[pos:pos+2] == '!1':
        return False, pos + 2
    if s[pos:pos+4] == 'null':
        return None, pos + 4
    if s[pos:pos+9] == 'undefined':
        return None, pos + 9
    if s[pos:pos+4] == 'true':
        return True, pos + 4
    if s[pos:pos+5] == 'false':
        return False, pos + 5

    # Number (including negative)
    m = re.match(r'-?\d+(?:\.\d+)?', s[pos:])
    if m:
        num_str = m.group(0)
        val = float(num_str) if '.' in num_str else int(num_str)
        return val, pos + len(num_str)

    # Unquoted identifier (treat as string)
    m = re.match(r'[A-Za-z_$][\w$]*', s[pos:])
    if m:
        return m.group(0), pos + len(m.group(0))

    # Skip unknown char
    return None, pos + 1


def _parse_backtick(s, pos):
    pos += 1  # skip opening `
    result = []
    while pos < len(s):
        ch = s[pos]
        if ch == '`':
            return ''.join(result), pos + 1
        if ch == '\\' and pos + 1 < len(s):
            nch = s[pos + 1]
            result.append({'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '`': '`'}.get(nch, nch))
            pos += 2
        elif ch == '$' and pos + 1 < len(s) and s[pos + 1] == '{':
            # Template expression - skip it (not used in data)
            depth = 1
            pos += 2
            while pos < len(s) and depth > 0:
                if s[pos] == '{':
                    depth += 1
                elif s[pos] == '}':
                    depth -= 1
                pos += 1
        else:
            result.append(ch)
            pos += 1
    return ''.join(result), pos


def _parse_dquote(s, pos):
    pos += 1
    result = []
    while pos < len(s):
        ch = s[pos]
        if ch == '"':
            return ''.join(result), pos + 1
        if ch == '\\' and pos + 1 < len(s):
            nch = s[pos + 1]
            result.append({'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', '"': '"'}.get(nch, nch))
            pos += 2
        else:
            result.append(ch)
            pos += 1
    return ''.join(result), pos


def _parse_squote(s, pos):
    pos += 1
    result = []
    while pos < len(s):
        ch = s[pos]
        if ch == "'":
            return ''.join(result), pos + 1
        if ch == '\\' and pos + 1 < len(s):
            nch = s[pos + 1]
            result.append({'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', "'": "'"}.get(nch, nch))
            pos += 2
        else:
            result.append(ch)
            pos += 1
    return ''.join(result), pos


def _parse_array(s, pos):
    pos += 1  # skip [
    result = []
    while pos < len(s):
        # skip whitespace & commas
        while pos < len(s) and s[pos] in ' \t\n\r,':
            pos += 1
        if pos >= len(s) or s[pos] == ']':
            pos += 1
            return result, pos
        val, pos = parse_js_value(s, pos)
        result.append(val)
    return result, pos


def _parse_object(s, pos):
    pos += 1  # skip {
    result = {}
    while pos < len(s):
        # skip whitespace & commas
        while pos < len(s) and s[pos] in ' \t\n\r,':
            pos += 1
        if pos >= len(s) or s[pos] == '}':
            pos += 1
            return result, pos
        # Parse key
        key, pos = parse_js_value(s, pos)
        # skip whitespace and colon
        while pos < len(s) and s[pos] in ' \t\n\r:':
            pos += 1
        # Parse value
        val, pos = parse_js_value(s, pos)
        if key is not None:
            result[str(key)] = val
    return result, pos


# ---------------------------------------------------------------------------
# Extract a named JS variable's value from the bundle
# ---------------------------------------------------------------------------

def extract_var(content, var_name, search_from=400000):
    """Find 'var NAME=...' or bare 'NAME=...' assignment and parse the value.
    Searches from search_from to skip React framework variable reuse."""
    def find_data_assignment(needle, start_pos):
        """Find needle from start_pos and return the start of the value, or -1."""
        idx = content.find(needle, start_pos)
        if idx == -1:
            return -1
        pos = idx + len(needle)
        while pos < len(content) and content[pos] in ' \t':
            pos += 1
        # Must start with data ([, {, backtick, quote)
        if pos < len(content) and content[pos] in '[{`"\'':
            return pos
        return -1

    # Try with 'var ' prefix first (from data section)
    for needle in [f'var {var_name}=', f',{var_name}=', f';{var_name}=', f'{var_name}=']:
        start = find_data_assignment(needle, search_from)
        if start != -1:
            val, _ = parse_js_value(content, start)
            return val
        # Fall back to full file search
        start = find_data_assignment(needle, 0)
        if start != -1:
            val, _ = parse_js_value(content, start)
            return val
    return None


# ---------------------------------------------------------------------------
# Extract each data section
# ---------------------------------------------------------------------------

def extract_all(content):
    print("Extracting monster list (nr)...")
    nr = extract_var(content, 'nr')

    print("Extracting location data (Gi)...")
    gi = extract_var(content, 'Gi')

    print("Extracting ride data (qi)...")
    qi = extract_var(content, 'qi')

    print("Extracting bingo data (io)...")
    io_data = extract_var(content, 'io')

    print("Extracting stats data (ua)...")
    ua = extract_var(content, 'ua')
    stat_keys = ['hp', 'attack', 'crit', 'speed', 'defense', 'stRecovery', 'stInitial']
    stats = {}
    if ua:
        for name, arr in ua.items():
            if isinstance(arr, list) and len(arr) == 7:
                stats[name] = dict(zip(stat_keys, arr))

    print("Extracting elemental weakness data (Ba)...")
    ba = extract_var(content, 'Ba')
    elem_keys = ['neutral', 'fire', 'water', 'thunder', 'ice', 'dragon']
    weaknesses = {}
    if ba:
        for name, arr in ba.items():
            if isinstance(arr, list) and len(arr) == 6:
                weaknesses[name] = dict(zip(elem_keys, arr))

    print("Extracting feral name aliases (Va)...")
    va = extract_var(content, 'Va') or {}

    print("Extracting gene data (Ua)...")
    ua_genes = extract_var(content, 'Ua') or {}

    print("Extracting status resistance data (lo)...")
    lo = extract_var(content, 'lo') or {}
    status_keys = ['poison', 'burn', 'paralysis', 'sleep', 'blastblight', 'bleeding',
                   'blind', 'stun', 'typeseal', 'skillseal', 'cyclone', 'ko']
    status_res = {}
    for name, arr in lo.items():
        if isinstance(arr, list) and len(arr) == 12:
            status_res[name] = dict(zip(status_keys, arr))

    print("Extracting mutation data (Zi)...")
    zi = extract_var(content, 'Zi') or []

    print("Extracting invasive data (Yi)...")
    yi = extract_var(content, 'Yi') or []

    return {
        'nr': nr,
        'gi': gi,
        'qi': qi,
        'io': io_data,
        'stats': stats,
        'weaknesses': weaknesses,
        'va': va,
        'genes': ua_genes,
        'statusRes': status_res,
        'mutations': zi,
        'invasives': yi,
    }


# ---------------------------------------------------------------------------
# Combine into unified monster list
# ---------------------------------------------------------------------------

def rr(name_en):
    """Generate monster ID from English name (mirrors JS rr function)."""
    return re.sub(r'(^_|_$)', '', re.sub(r'[^a-z0-9]+', '_', name_en.lower()))


def build_monsters(data):
    nr = data['nr']
    gi = data['gi'] or {}
    qi = data['qi'] or {}
    io_data = data['io'] or {}
    stats = data['stats'] or {}
    weaknesses = data['weaknesses'] or {}
    va = data['va'] or {}
    genes = data['genes'] or {}
    status_res = data['statusRes'] or {}
    mutations = data['mutations'] or []
    invasives = data['invasives'] or []

    # Build mutation lookup: source monster name -> list of deviant monsters
    mutation_by_source = {}
    for m in mutations:
        for src in m.get('source', '').split(' / '):
            src = src.strip()
            if src not in mutation_by_source:
                mutation_by_source[src] = []
            mutation_by_source[src].append({
                'result': m.get('result'),
                'resultJP': m.get('resultJP'),
                'condition': m.get('condition'),
            })

    # Build invasive lookup: base monster -> invasive info
    invasive_by_base = {}
    for inv in invasives:
        base = inv.get('baseMonster')
        if base:
            invasive_by_base[base] = inv

    monsters = []
    for group in (nr or []):
        category = group.get('category', '')
        for m in group.get('monsters', []):
            name = m.get('name', '')
            name_en = m.get('nameEN', '')
            name_jp = m.get('nameJP', '')
            species = m.get('species', '')
            normal_attack = m.get('normalAttack', '-')
            special_attacks_raw = m.get('specialAttacks', '-')

            mid = rr(name_en)

            # Parse specialAttacks: "[Condition]: Type / [Condition2]: Type2"
            def parse_special(s):
                if not s or s.strip() == '-':
                    return []
                parts = []
                for seg in s.split('/'):
                    seg = seg.strip()
                    match = re.match(r'\[(.+?)\]:\s*(.+)', seg)
                    if match:
                        parts.append({'condition': match.group(1), 'type': match.group(2).strip()})
                    elif seg:
                        parts.append({'condition': '', 'type': seg})
                return parts

            # Elemental weakness - resolve Va aliases for Feral monsters
            weak_key = va.get(name_en, name_en)
            elem_weak = weaknesses.get(weak_key) or weaknesses.get(name_en)

            monster = {
                'id': mid,
                'name': name,
                'nameEN': name_en,
                'nameJP': name_jp,
                'species': species,
                'category': category,
                'normalAttack': normal_attack,
                'specialAttacks': parse_special(special_attacks_raw),
            }

            # Location & obtain method
            loc = gi.get(name_en)
            if loc:
                monster['locations'] = loc.get('locations', '-')
                monster['obtainMethod'] = loc.get('obtainMethod', '-')

            # Ride info
            ride = qi.get(name_en)
            if ride:
                monster['rideInfo'] = {
                    'star': ride.get('star'),
                    'attackElement': ride.get('attackElement'),
                    'abilities': {
                        'fly': ride.get('fly', False),
                        'climb': ride.get('climb', False),
                        'swim': ride.get('swim', False),
                        'jump': ride.get('jump', False),
                        'roar': ride.get('roar', False),
                        'stealth': ride.get('stealth', False),
                        'melee': ride.get('melee', False),
                        'breath': ride.get('breath', False),
                        'burrow': ride.get('burrow', False),
                    }
                }

            # Stats
            stat = stats.get(name_en)
            if stat:
                monster['stats'] = stat

            # Elemental weaknesses
            if elem_weak:
                monster['elementalWeakness'] = elem_weak

            # Status resistance
            sr = status_res.get(name_en)
            if sr:
                monster['statusResistance'] = sr

            # Bingo bonuses
            bingo = io_data.get(name_en) if io_data else None
            if bingo:
                monster['bingoBonus'] = bingo

            # Genes (JP names)
            gene_list = genes.get(name_en)
            if gene_list:
                monster['genes'] = gene_list

            # Mutations (deviants this monster can become)
            mut = mutation_by_source.get(name)
            if mut:
                monster['canMutateTo'] = mut

            # This monster is itself a deviant of something
            for m2 in mutations:
                if m2.get('result') == name:
                    monster['mutatedFrom'] = {
                        'source': m2.get('source'),
                        'condition': m2.get('condition'),
                    }
                    break

            # Invasive info
            inv = invasive_by_base.get(name)
            if inv:
                monster['invasiveInfo'] = {
                    'invasiveName': inv.get('invasive'),
                    'invasiveJP': inv.get('invasiveJP'),
                    'region': inv.get('region'),
                    'location': inv.get('location'),
                    'requirement': inv.get('requirement'),
                    'method': inv.get('method'),
                    'unlocksMonster': inv.get('unlocksMonster'),
                }

            monsters.append(monster)

    return monsters


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    content = get_bundle()
    data = extract_all(content)

    monsters = build_monsters(data)
    print(f"\nBuilt {len(monsters)} monsters.")

    # Quick sanity check
    sample = next((m for m in monsters if m['nameEN'] == 'Rathalos'), None)
    if sample:
        print(f"\nSample (Rathalos):")
        print(json.dumps(sample, ensure_ascii=False, indent=2))

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(monsters, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {len(monsters)} monsters to {OUTPUT_FILE}")


if __name__ == '__main__':
    main()
