# 1. Why this project exists, and how it is built

## The problem in plain words
A manager opens a report: "Revenue this quarter is flat." Flat hides everything. One region may be collapsing while others grow. To act, the manager needs to know **where** (region, category, product) and **why** (fewer sales, or lower prices?). Spreadsheets emailed around can't answer that reliably or quickly.

## The solution in one sentence
Collect the sales data, clean it, store it in a well-designed database, compute agreed-upon KPIs with SQL, show them in a dashboard that drills down from company to product, and add a short written "so what" so nobody has to guess what the charts mean.

## The five business questions (we design everything backwards from these)
1. Is revenue really dropping, by how much, since when?
2. Which regions drive the change?
3. Which products / categories drive it?
4. Is it a **volume** problem (fewer units) or a **price** problem (discounts, mix)?
5. Are margin and customer health also deteriorating?

Every table, query and chart exists to answer one of these. If something doesn't, it doesn't belong.

## The dev cycle you asked for, mapped to the code
| Step | What we did | Where |
|---|---|---|
| Frame the questions | 5 questions + KPI definitions | `docs/04_QUESTIONS_AND_KPIS.md` |
| Acquire data | messy CSVs with a planted story | `bpd/generate_data.py` |
| Clean | pandas rules, every fix counted | `bpd/clean.py` |
| Model | star schema (1 fact + 4 dimensions) | `sql/01_schema.sql`, `bpd/warehouse.py` |
| Write SQL | KPI queries, window functions, bridge | `sql/queries/*.sql` |
| First dashboard | 5 tabs: Overview, Where, What, Why, So-what | `app/dashboard.py` |
| Review as stakeholder + "so what" | critique log + auto summary | `docs/05_...`, `bpd/insights.py` |
| Scale | incremental load, aggregates, scheduling, RLS | `warehouse.py`, `refresh.py`, `security.py` |

## Key design decisions and WHY
- **Star schema** (a central fact table of numbers + small descriptive dimension tables). Queries become simple joins, BI tools understand it, and adding a new region or product is one row in one table.
- **Grain = one order line.** Defining "what one row means" first prevents double counting. Every `COUNT(*)` of facts is therefore a count of orders.
- **Surrogate keys** (`region_key`) separate the warehouse from source-system IDs (`R3`), so source changes don't break history.
- **SQLite**: zero install, a real SQL engine with window functions. The SQL is standard enough to port to PostgreSQL/BigQuery/Snowflake.
- **Pre-aggregated table (`agg_monthly`)**: the dashboard asks "revenue by month/region/category" constantly; computing it once is far cheaper than scanning every order each click.
- **Incremental load with a watermark**: only new rows are processed after the first run.
- **Row-level security with views**: users only ever query views that contain their allowed rows, so a coding mistake in the dashboard cannot leak data.
- **Counted cleaning**: stakeholders trust numbers when you can show what was removed (`quality_report.json`).
- **Rule-based insights, not an AI model**: deterministic and auditable; the same inputs always give the same sentences.
- **Volume vs price/mix bridge**: splits a revenue change into two parts that add up exactly, which is the direct answer to question 4.

## Honest limitations
Synthetic data; demo login (not real authentication); SQLite is single-writer; "price/mix" shows *what* changed arithmetically, not *why* (stock-outs, competitors) - that needs people and other data.
