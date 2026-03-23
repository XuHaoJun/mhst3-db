# MHST3 魔物資料庫 (Monster Hunter Stories 3 Database)

儲存著 MHST3（Monster Hunter Stories 3: Twisted Reflection）的完整魔物資料庫，支援透過對話式 AI 查詢魔物資訊與基因組合建議。

## 查詢範例

| 問題 | 查詢意圖 |
|------|----------|
| 天惠砂海有哪些速度型魔物？ | 地點 + 攻擊類型 |
| 火龍的屬性弱點？ | 特定魔物 + 弱點 |
| 哪些魔物有豪火球基因？ | 基因搜尋 |
| 攻擊力最高的飛龍種？ | 排序查詢 |
| 能飛的魔物有哪些？ | 騎乘能力 |
| 大弱點火的魔物？ | 屬性弱點 |

## 專案結構

```
mhst3-db/
├── monsters.json       # 魔物資料庫（80+ 隻魔物）
├── retrieve.py         # 查詢引擎（filter + 排序）
└── .claude/skills/     # 對話式技能
    ├── mhst3-query/     # 魔物查詢技能
    └── mhst3-gameplay/ # 遊戲玩法技能
```

## 對話式智能查詢

透過 AI 對話，您可以輕鬆探索魔物資料，並在查到特定魔物後，進一步詢問基因組合建議：

### 1. mhst3-query（魔物查詢）

當您想了解魔物資訊時使用，例如：
- 查詢特定魔物的屬性弱點
- 找出台基爾坎的速度型魔物
- 哪些魔物有特定基因（如豪火球）
- 攻擊力最高的飛龍種
- 可騎乘的魔物列表

### 2. mhst3-gameplay（遊戲技巧）

當您需要遊戲建議時使用，例如：
- 攻擊類型取勝策略（Power/Technique/Speed）
- Head-to-Head 對決技巧
- 基因系統與賓果搭配建議
- 怪物蛋取得與品質判斷
- 戰鬥技巧與培養建議

### 智能對話流程

1. **先查詢魔物**：「火龍的屬性弱點是什麼？」
2. **再問基因組合**：「火龍推薦什麼基因搭配？」

AI 會自動整合 `mhst3-query` 的魔物資料與 `mhst3-gameplay` 的遊戲知識，為您提供個人化的基因組合建議。

## 魔物資料欄位

| 欄位 | 說明 |
|------|------|
| `name` / `nameEN` / `nameJP` | 中/英/日文名稱 |
| `species` | 種類（草食種、飛龍種、古龍種等） |
| `category` | 分類（一般、兇異魔物、天變古龍、侵獸） |
| `stats` | 能力傾向（HP/攻擊/會心/速度/防禦/耐力） |
| `normalAttack` | 通常攻擊屬性（力量/速度/技巧） |
| `specialAttacks` | 特殊狀態攻擊 |
| `elementalWeakness` | 六屬性弱點 |
| `statusResistance` | 狀態耐性 |
| `rideInfo` | 騎乘能力（星等、屬性、技能） |
| `genes` | 羈絆基因列表 |
| `locations` | 出現地點 |
| `bingoBonus` | 賓果加成 |
| `canMutateTo` / `mutatedFrom` | 突然變異資訊 |

## 指令列查詢

```bash
python3 retrieve.py <<'FILTER'
{
  "filters": [
    {"field": "locations", "op": "contains", "value": "天惠砂海"},
    {"field": "normalAttack", "op": "eq", "value": "速度"}
  ],
  "relevant_fields": ["stats", "elementalWeakness"],
  "sort_by": "stats.attack",
  "sort_order": "desc",
  "limit": 10
}
FILTER
```

## Filter 操作符

| 操作符 | 說明 | 範例 |
|--------|------|------|
| `eq` | 精確相等 | `normalAttack eq 速度` |
| `ne` | 不等於 | `species ne 草食種` |
| `contains` | 字串包含 | `locations contains 天惠砂海` |
| `in` | 值在清單中 | `species in ["飛龍種","古龍種"]` |
| `gte/lte/gt/lt` | 數值比較 | `stats.attack gte 8` |
| `array_contains` | 陣列包含 | `genes array_contains 豪火球` |
| `exists` | 欄位存在 | `rideInfo exists` |

## 遊戲資料來源

- 攻擊類型：Power > Technique > Speed > Power
- 基因稀有度：S < M < L < XL
- Den 等級：普通（白）< 稀有（黃）< 超稀有（藍）
- 蛋光澤：普通 < 金色 < 彩虹（基因最好）
