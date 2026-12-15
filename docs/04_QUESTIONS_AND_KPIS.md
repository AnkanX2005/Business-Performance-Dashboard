# 4. Business questions and KPI definitions

| # | Question | Answered by | Where |
|---|---|---|---|
| 1 | Is revenue dropping? since when? | `monthly_trend.sql` (MoM, YoY) | Overview tab |
| 2 | Which regions? | `revenue_bridge.sql` pivot | Where tab |
| 3 | Which products/categories? | `revenue_bridge.sql`, `product_bridge.sql` | Where + What tabs |
| 4 | Volume or price? | volume_effect vs price_mix_effect | What tab, So-what |
| 5 | Margin / customers healthy? | margin %, discount %, AOV, active customers | Why tab |

## KPI dictionary (one definition, used everywhere)
| KPI | Definition |
|---|---|
| Gross revenue | quantity x unit price (before discount) |
| Revenue (net) | gross revenue - discount amount; excludes cancelled orders |
| Gross profit | revenue - quantity x unit cost |
| Gross margin % | gross profit / revenue x 100 |
| Orders | number of completed order lines |
| AOV | revenue / orders |
| Discount rate % | discount amount / gross revenue x 100 |
| Active customers | distinct customers with >= 1 order in the month |
| MoM / YoY % | (this - comparison) / comparison x 100 |
| Volume effect | (units now - units before) x net price before |
| Price/mix effect | (net price now - net price before) x units now |
