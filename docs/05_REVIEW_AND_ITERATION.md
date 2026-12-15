# 5. Stakeholder review and iteration log

## Review checklist (ask these as the CEO would)
1. Can I tell in 10 seconds whether we are up or down? (KPI cards + colours)
2. Is the comparison fair? (YoY default removes festive seasonality)
3. Do I know what to do next? (So-what tab with actions)
4. Can I trust the numbers? (quality report, reconciliation test, one KPI dictionary)
5. Does each manager only see their own region? (RLS)
6. Is it fast? (pre-aggregated table + 5-minute cache)

## Iteration log
| Version | Feedback (simulated stakeholder) | Change made |
|---|---|---|
| v1 | "+18 % vs last quarter, why worry?" | Added same-months-last-year comparison as default; warning that festive months flatter sequential growth |
| v1 | "Which product? Which region?" | Added region x category heatmap and product bridge |
| v1 | "Are we losing money to discounts?" | Added discount-rate trend and discount-aware action rule |
| v2 | "Insight said discounts are fine, but East Electronics discounts tripled" | Action rule now checks the **worst segment's** discount rate, not the company average |
| v2 | "Numbers in millions are hard to read" | Indian formatting (L / Cr) |
| next | Ideas: targets vs actual, alerting by email/Telegram when a segment drops > 20 %, customer cohorts, forecast |

## How to collect real feedback
Share the dashboard with 3 stakeholders, watch them use it for 10 minutes without helping, note where they hesitate, and log each point here with the fix.
