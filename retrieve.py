#!/usr/bin/env python3
"""
MHST3 Monster Database - Pure Python Filter Engine
Reads a filter spec JSON from stdin, applies to monsters.json, prints results.

Usage:
  python3 retrieve.py <<'EOF'
  {"filters": [...], "relevant_fields": [...], "sort_by": null, "limit": 20}
  EOF
"""

import json
import sys
from pathlib import Path

MONSTERS_FILE = Path(__file__).parent / "monsters.json"

# Always included regardless of relevant_fields
BASE_FIELDS = {"name", "nameEN", "nameJP", "species", "normalAttack", "specialAttacks", "category"}


# ---------------------------------------------------------------------------
# Field access
# ---------------------------------------------------------------------------

def get_nested(obj, field_path):
    """Get value at dot-notation path. e.g. 'rideInfo.abilities.fly'"""
    val = obj
    for part in field_path.split("."):
        if val is None:
            return None
        if isinstance(val, dict):
            val = val.get(part)
        else:
            return None
    return val


# ---------------------------------------------------------------------------
# Filter operators
# ---------------------------------------------------------------------------

def match(monster, f):
    """Return True if monster satisfies filter condition f."""
    field = f["field"]
    op    = f["op"]
    value = f.get("value")

    fv = get_nested(monster, field)

    if op == "exists":
        return fv is not None and fv != "" and fv != [] and fv != "-"

    if op == "not_exists":
        return fv is None or fv == "" or fv == [] or fv == "-"

    if fv is None:
        return False

    if op == "eq":
        return str(fv).lower() == str(value).lower()

    if op == "ne":
        return str(fv).lower() != str(value).lower()

    if op == "contains":
        return str(value).lower() in str(fv).lower()

    if op == "in":
        vals = [str(v).lower() for v in (value if isinstance(value, list) else [value])]
        return str(fv).lower() in vals

    if op in ("gte", "lte", "gt", "lt"):
        try:
            fv_n, val_n = float(fv), float(value)
        except (TypeError, ValueError):
            return False
        return {"gte": fv_n >= val_n, "lte": fv_n <= val_n,
                "gt":  fv_n >  val_n, "lt":  fv_n <  val_n}[op]

    if op == "array_contains":
        # fv must be a list; checks if any element contains value as substring
        if not isinstance(fv, list):
            return False
        needle = str(value).lower()
        return any(needle in str(item).lower() for item in fv)

    if op == "any_eq":
        # For specialAttacks[].type: any element's 'type' field == value
        if not isinstance(fv, list):
            return False
        needle = str(value).lower()
        return any(
            str(item.get("type", "")).lower() == needle
            for item in fv if isinstance(item, dict)
        )

    if op == "any_contains":
        # specialAttacks[].type contains value (for partial match)
        if not isinstance(fv, list):
            return False
        needle = str(value).lower()
        return any(
            needle in str(item.get("type", "")).lower()
            for item in fv if isinstance(item, dict)
        )

    return False


# ---------------------------------------------------------------------------
# Filter engine
# ---------------------------------------------------------------------------

def apply_filters(monsters, spec):
    filters     = spec.get("filters", [])
    sort_by     = spec.get("sort_by")
    sort_order  = spec.get("sort_order", "desc")
    limit       = int(spec.get("limit", 20))
    rel_fields  = spec.get("relevant_fields", [])

    # Filter
    result = [m for m in monsters if all(match(m, f) for f in filters)]

    # Sort
    if sort_by:
        desc = sort_order == "desc"

        def sort_key(m):
            v = get_nested(m, sort_by)
            if v is None:
                return -9999 if desc else 9999
            try:
                return float(v)
            except (TypeError, ValueError):
                return str(v)

        result.sort(key=sort_key, reverse=desc)

    result = result[:limit]

    # Trim fields
    keep = BASE_FIELDS | set(rel_fields)
    trimmed = [{k: v for k, v in m.items() if k in keep} for m in result]

    return trimmed


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Read filter spec from stdin
    raw = sys.stdin.read().strip()
    if not raw:
        spec = {}
    else:
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError as e:
            print(json.dumps({"error": f"Invalid filter JSON: {e}"}, ensure_ascii=False))
            sys.exit(1)

    # Load monsters
    with open(MONSTERS_FILE, encoding="utf-8") as f:
        monsters = json.load(f)

    result = apply_filters(monsters, spec)

    output = {
        "count": len(result),
        "monsters": result
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
