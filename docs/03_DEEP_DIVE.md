# 3. Deep dive: every module, import, library and function

Read this top to bottom and you can answer almost any question about the project.

---
## Part 0 - Concepts you need first

| Term | Plain meaning |
|---|---|
| **Pipeline** | A chain of steps where each step's output feeds the next (raw -> clean -> database -> report). |
| **ETL** | Extract (read), Transform (clean/shape), Load (store). Our `clean.py` = T, `warehouse.py` = L, the CSVs = E. |
| **Data warehouse** | A database designed for reading/analysis, not for running a shop. Ours is one SQLite file. |
| **Fact table** | Rows of events with numbers (each sale: revenue, cost). Grows large. |
| **Dimension table** | Small descriptive lists (which product, which region). Used to slice facts. |
| **Star schema** | Fact in the middle, dimensions around it, drawn like a star. |
| **Grain** | What one fact row means. Ours: one order line. |
| **Surrogate key** | A meaningless integer ID the warehouse invents (`region_key`), vs. the natural key from the source (`R3`). |
| **KPI** | Key Performance Indicator: a number with an agreed definition (e.g. Gross margin % = gross profit / revenue). |
| **Incremental load** | Process only what's new instead of everything. |
| **Watermark** | A bookmark: "I have loaded up to this date." |
| **Idempotent** | Running twice gives the same result as once. Our loads are idempotent (`INSERT OR IGNORE`). |
| **Materialized / pre-aggregated table** | A table that stores pre-computed summaries so queries are fast. |
| **RLS** | Row-level security: different people see different rows of the same table. |
| **MoM / YoY** | Month-over-month / year-over-year percentage change. |
| **AOV** | Average order value = revenue / orders. |
| **Bridge (variance analysis)** | Splitting a change in revenue into causes that add up to the total. |

---
## Part 1 - Libraries and dependencies

### Third-party (installed by `pip install -r requirements.txt`)
| Library | What it is | What we use it for | How it works (simple) | Depends on |
|---|---|---|---|---|
| **pandas** | Table ("DataFrame") library | Reading CSVs, cleaning, merging, writing CSVs, running SQL into tables (`read_sql_query`) | Stores each column as an array and applies the operation to the entire column at once (vectorised) instead of looping | numpy, python-dateutil, pytz |
| **numpy** | Fast numeric arrays | Random number generation in `generate_data.py` (`default_rng`, `choice`, `poisson`, `normal`) | Arrays are stored in contiguous C memory, so math is far faster than Python lists | (none) |
| **streamlit** | Turns a Python script into a web app | The whole dashboard UI: tabs, sliders, metrics, caching | Re-runs your script top-to-bottom whenever a widget changes and draws the output | pandas, numpy, tornado, plotly-compatible renderers etc. |
| **plotly** | Interactive charts | Lines, bars, heatmap, stacked bars in the dashboard | Builds a JSON figure description; the browser draws it with JavaScript (hover, zoom) | numpy |
| **pytest** | Test runner | Automatic checks in `tests/` | Finds functions named `test_*`, runs them, reports pass/fail; "fixtures" provide setup | (none) |

### Python standard library (ships with Python; nothing to install)
| Module | Purpose here |
|---|---|
| `sqlite3` | Talk to the SQLite database file: connect, run SQL, fetch rows. |
| `pathlib.Path` | Build file paths that work on Windows/Mac/Linux (`ROOT / "data"`). |
| `argparse` | Command-line options like `--generate`, `--full-refresh`. |
| `logging` | Timestamped progress messages (better than `print` for scheduled jobs). |
| `datetime` | Timestamps for the run log. |
| `json` | Write/read `quality_report.json`. |
| `time` | `time.sleep()` between scheduled refreshes. |
| `sys` | `sys.path.insert` so Streamlit can find our `bpd` package. |
| `__future__.annotations` | Lets us write type hints like `str | None` on older Python versions; hints are documentation, not enforcement. |

---
## Part 2 - Data flow between modules (one sentence per arrow)

```
generate_data --writes--> data/raw/*.csv
clean.load_raw --reads--> raw DataFrames
clean.clean_all --returns--> {regions, products, customers, fact_orders, report}
clean.save_processed --writes--> data/processed/*.csv + quality_report.json
warehouse.load_dimensions --upserts--> dim_* tables
warehouse.load_fact_incremental --inserts new--> fact_sales (+ moves watermark)
warehouse.refresh_aggregates --rebuilds months--> agg_monthly
security.apply_rls --creates--> TEMP VIEWS v_agg_monthly, v_sales_detail (per connection)
kpis.run_query --runs sql/queries/*.sql against the views--> DataFrames
insights.generate_insights --turns DataFrames into--> markdown text
app/dashboard.py --calls kpis + insights--> charts/tables in the browser
pipeline.run_pipeline --calls all of the above in order
refresh.main --calls run_pipeline on a schedule
```

---
## Part 3 - Module by module

### `bpd/config.py` - the single source of settings
No imports except `pathlib.Path`.
- `ROOT = Path(__file__).resolve().parent.parent`: `__file__` is this file's path; `.resolve()` makes it absolute; `.parent.parent` goes up two levels (file -> `bpd/` -> project). All other paths hang off ROOT, so the project works from any folder.
- `RAW_DIR, PROCESSED_DIR, WAREHOUSE_DIR, DB_PATH, SQL_DIR, INSIGHTS_DIR`: where things live.
- `SEED`: makes random data reproducible.
- `START_DATE/END_DATE/BASE_ORDERS_PER_DAY/ANNUAL_GROWTH/DROP_START`: knobs for the synthetic data and the planted problem.
- `LOOKBACK_DAYS`: how many days before the watermark we re-read (late-arriving data).
- `USERS`: demo permission table: user -> label + allowed regions (`"ALL"` or a list). `SYSTEM_USER`: the pipeline's own identity.
- **Why a config file?** One place to change a value; tests can swap paths using `monkeypatch`.
- Important detail: other modules write `config.DB_PATH` (attribute access at run time), not `from config import DB_PATH`, so tests can replace values.

### `bpd/generate_data.py` - step 0, acquire
Imports: `argparse` (CLI), `numpy as np` (random numbers), `pandas as pd` (tables), `config`.
- Constants `REGIONS`, `PRODUCTS`, `CATEGORY_WEIGHT`, `SEASON`: the fake company (5 regions, 16 products in 4 categories, festive bump in Oct-Dec).
- `make_dimensions(rng)`: builds region, product, customer tables. `rng` is NumPy's random generator created from the seed. `rng.choice(..., p=[...])` picks with given probabilities.
- `make_orders(rng, ...)`: loops over each day. For each day: expected orders `lam = base x growth x season x weekend`; `rng.poisson(lam)` draws the actual count (Poisson = natural model for "number of events per day"). For each order it picks region, product, discount, customer, quantity, price (list price x small noise). **The planted story:** after `DROP_START`, 55 % of East/Electronics orders are removed (`keep` mask) and survivors get +12 pts discount; Central/Fashion loses 30 % from Aug. Returns one big DataFrame via `pd.concat`.
- `make_messy(orders, seed)`: injects realistic dirt using a *separate* random generator (`seed+1`) so the clean history stays identical when you generate more days: region spelling variants (`variant()` inner function), 1 % missing region, 5 % dates as `dd/mm/yyyy`, 2 % prices like `₹1,299.00`, 3 % missing discount, 0.4 % quantity `-1`, 1 % duplicated rows, then shuffle.
- `main(end_date)`: builds everything, writes the four CSVs. `--end-date` lets us pretend "data only exists until X" (used to demo incremental loads).

### `bpd/clean.py` - step 1, transform
Imports: `json`, `pandas as pd`, `config`.
- `load_raw()`: reads each CSV with `dtype=str` so nothing is auto-converted (we want to *see* `₹1,299`).
- `_parse_dates(s)`: try ISO format `%Y-%m-%d` with `errors="coerce"` (failures become NaT = "not a time"), try `%d/%m/%Y` separately, then `iso.fillna(dmy)` combines them. Explicit formats avoid the classic 05/03 = May or March ambiguity.
- `_parse_money(s)`: regex `[^0-9.\-]` removes everything that isn't a digit, dot or minus, then `pd.to_numeric(errors="coerce")`.
- `clean_dimensions(raw)`: strips whitespace, drops duplicate IDs, converts price/cost to numbers.
- `clean_orders(raw_orders, dims)`: the heart. In order:
  1. normalise column names; drop exact duplicate rows, then duplicate `order_id`s;
  2. *count* fixable issues (dd/mm dates, symbol prices, missing discounts) then parse; discount NaN -> 0 and clipped to 0-0.9;
  3. region: `.str.strip().str.title()` turns `" EAST "` into `East`, `.map(name_to_id)` converts to `R3`; blanks are filled from the customer's home region (`fillna(df["customer_id"].map(cust_region))`);
  4. inner function `drop(mask, reason)` removes rows and records the count under that reason (`nonlocal df` lets it reassign the outer variable). Reasons: bad date, quantity <= 0, price <= 0, unknown product/customer/region, cancelled;
  5. derive money: gross = qty x price; discount_amount = gross x discount; revenue = gross - discount; cost = qty x unit_cost (looked up from products); gross_profit = revenue - cost.
  Returns `(fact, report)`.
- `clean_all`, `save_processed`: bundle results; write CSVs and the JSON audit report.
- **Why count everything?** Trust. A manager can ask "how many rows did you throw away?" and the answer is a file.

### `sql/01_schema.sql` - the model
- `PRAGMA foreign_keys = ON`: make SQLite enforce relationships (a sale can't point to a non-existent product).
- `dim_date`: one row per calendar day with `year_month` ('2026-03'), weekday, etc. Having a date dimension makes "group by month" trivial and consistent.
- `dim_region/product/customer`: `INTEGER PRIMARY KEY AUTOINCREMENT` = surrogate key; `UNIQUE` natural key (`region_id`) lets upserts find the existing row.
- `fact_sales`: `order_id PRIMARY KEY` (duplicates impossible), foreign keys to the four dimensions, `CHECK (quantity > 0)` (database refuses bad data), numeric measures. Three indexes speed up filtering by date/region/product.
- `agg_monthly`: pre-aggregated by month x region x category.
- `etl_watermark`, `etl_run_log`: bookkeeping and monitoring.
- `CREATE TABLE IF NOT EXISTS` everywhere: safe to run repeatedly.

### `bpd/warehouse.py` - step 2, load
Imports: `sqlite3`, `datetime`, `pandas`, `config`.
- `connect()`: ensures folder exists, opens the DB file, enables foreign keys.
- `init_schema(conn)`: reads and executes `01_schema.sql` (`executescript` runs many statements).
- `_rows(df)`: converts a DataFrame into plain Python tuples. Needed because `sqlite3` can't store NumPy integer types.
- `build_dim_date(start, end)`: `pd.date_range` creates every day; `.dt.strftime`, `.dt.quarter`, `.dt.dayofweek` extract parts. `date_key` = integer like 20260315.
- `load_dimensions(conn, cleaned)`: `INSERT OR REPLACE` for dates; `INSERT ... ON CONFLICT(natural_key) DO UPDATE` ("upsert") for region/product/customer. Customers need `region_key`, so regions are loaded first and mapped with `merge`.
- `get_watermark(conn)`: reads the last loaded date.
- `load_fact_incremental(conn, fact)`:
  - no watermark -> first load, `since_month = "0000-00"` (rebuild all);
  - else keep rows with `order_date >= watermark - LOOKBACK_DAYS`;
  - translate natural IDs to surrogate keys with three `merge`s against the dimension tables;
  - `INSERT OR IGNORE`: rows whose `order_id` already exists are silently skipped, which makes reruns safe;
  - `conn.total_changes` before/after = rows actually inserted;
  - move the watermark forward (upsert into `etl_watermark`).
- `refresh_aggregates(conn, since_month)`: `DELETE` months >= since, then run `02_agg_monthly.sql` with the named parameter `:since_month`. Only affected months are recomputed.
- `log_run(...)`: appends success/failure into `etl_run_log`.

### `sql/02_agg_monthly.sql`
`INSERT INTO agg_monthly SELECT ... FROM fact_sales JOIN dim_date JOIN dim_region JOIN dim_product WHERE year_month >= :since_month GROUP BY year_month, region_name, category`. `COUNT(*)` = orders (grain!), `SUM(...)` for money.

### `bpd/security.py` - row-level security
Imports: `sqlite3`, `config`.
- `allowed_regions(conn, user_id)`: lists real regions from `dim_region`; system user gets all; unknown user -> `PermissionError` (deny by default); `"ALL"` or intersection of the user's list with real regions.
- `apply_rls(conn, user_id)`: builds `'East','West'` string from the allow-list, drops any old temp views, and creates `v_agg_monthly` (filtered aggregate) and `v_sales_detail` (fact joined with dimensions, filtered). `TEMP` views exist only for this connection, so two users never share them. Empty list -> `IN (NULL)` -> zero rows.
- **Why views?** Security lives *below* the queries. Even `SELECT * FROM v_sales_detail` can't escape the filter.
- In PostgreSQL you would write `CREATE POLICY ... USING (region = current_setting('app.region'))`.

### `sql/queries/*.sql` - the KPI layer (all read `v_*` views only)
- `monthly_trend.sql`: CTE `m` totals per month; then margin %, AOV, discount rate, and `LAG(revenue) OVER (ORDER BY year_month)` (previous row's value) for MoM and `LAG(revenue, 12)` (12 rows back) for YoY.
- `monthly_by_region_category.sql`: the small cube feeding trend charts.
- `customers_monthly.sql`: `COUNT(DISTINCT customer_key)` from the detail view (distinct counts can't be summed from aggregates).
- `revenue_bridge.sql`: two CTEs (`cur`, `prev`) sum a window of months per region x category; `keys` = every combination found in either; `LEFT JOIN`s fill missing sides with 0 via `COALESCE`.
  - `volume_effect = (units_now - units_before) x net_price_before`
  - `price_mix_effect = (net_price_now - net_price_before) x units_now`
  - They add up exactly to `revenue_delta` (algebra: cu*pp - pu*pp + cu*cp - cu*pp = cu*cp - pu*pp). A test checks this.
- `product_bridge.sql`: same at product level, plus discount rates.

### `bpd/kpis.py`
Imports: `sqlite3`, `pandas`, `config`.
- `load_sql(name)`: reads `sql/queries/<name>.sql`. Names are fixed in code, not user input.
- `run_query(conn, name, params)`: `pd.read_sql_query(sql, conn, params=dict)` -> DataFrame. Parameters are bound by SQLite (never pasted into the string) which prevents SQL injection.
- `latest_month(conn)`: newest month visible to that user.
- `shift_month("2026-11", -2)` -> `"2026-09"` using `pd.Period` arithmetic.
- `comparison_windows(latest, months, mode)`: returns the four month labels. `yoy` = same months a year earlier (removes seasonality); `previous` = the preceding block.
- `pct_change(cur, prev)`: returns `None` when prev is 0.
- `headline(bridge)`: sums the bridge to company KPIs for both periods (revenue, orders, margin %, AOV, discount %).

### `bpd/insights.py`
Imports: `sqlite3`, `kpis`.
- `fmt_inr(x)`: ₹ with Cr (1e7) / L (1e5) - how Indian managers read money.
- `generate_insights(conn, months, scope_label)`: runs YoY and previous-period bridges; picks YoY if last year exists; writes sections: Headline, Where (top 3 decliners and their share of all declines), Why (volume vs price/mix), Suggested actions (rules: if volume effect dominates -> investigate demand; if the worst segment's discount rate rose > 1 pt -> audit discounting), Caveats. Output is Markdown text.

### `bpd/pipeline.py`
Imports: `argparse`, `logging`, `datetime`, plus our modules.
- `run_pipeline(full_refresh, generate, end_date)`: (1) generate raw if asked or missing, (2) clean + save, (3) optionally delete DB, (4) in one transaction: schema, dimensions, incremental fact load, aggregates, run log, `commit`, (5) apply system RLS and write `insights/SO_WHAT.md`. On any exception: `rollback`, log a "failed" row, re-raise. `finally: conn.close()`.
- `if __name__ == "__main__":` block parses CLI flags only when run as a script.

### `bpd/refresh.py`
Imports: `argparse`, `logging`, `time`, `run_pipeline`.
`main()` loops: run pipeline, catch+log errors (so one bad night doesn't kill the scheduler), `sleep(every*60)`, or stop after one run with `--once`. Production alternatives: cron, Airflow, GitHub Actions (`.github/workflows/refresh.yml`).

### `app/dashboard.py`
Imports: `json`, `sys`, `Path` (path fix + reading the report), `pandas`, `plotly.express as px` (one-line charts), `plotly.graph_objects as go` (hand-built stacked bar), `streamlit as st`, and our `config, insights, kpis, security, warehouse`.
- `sys.path.insert(0, project_root)`: Streamlit runs the file from `app/`, so we add the project root so `import bpd` works.
- `open_conn(user_id)`: new connection + `apply_rls`. One per request because SQLite connections can't be shared across threads.
- `@st.cache_data(ttl=300)` on `query()` and `so_what()`: remembers results for 5 minutes keyed by (user, query, params) so clicking is instant; the user id is part of the key so people never see each other's cached data.
- Sidebar: demo user select, months slider, comparison mode radio, cache-clear button.
- Tab 1 Overview: 5 `st.metric` cards with deltas (`delta_color="inverse"` for discount rate because up is bad), revenue line, YoY bars coloured red when negative.
- Tab 2 Where: pivot region x category of `revenue_delta` -> `px.imshow` heatmap (red = loss); bars by region and category.
- Tab 3 What: top-10 product decliners as a stacked bar of volume vs price/mix effects + table.
- Tab 4 Why: discount rate and margin by region, active customers, AOV, Electronics revenue by region.
- Tab 5 So what / pipeline health: live Markdown from `insights`, last 10 pipeline runs, cleaning report JSON.
- Streamlit's model: every interaction re-runs the whole script; caching prevents recomputation.

### `tests/`
- `conftest.py`: fixture `sandbox` uses `monkeypatch.setattr` to redirect all paths into a temp folder so tests never touch real data.
- `test_clean.py`: a 5-row hand-made dataset covering duplicate, symbol price, dd/mm date, blank region, negative quantity, cancelled; asserts the counts and exact money maths (2 x 1000 with 10 % discount -> revenue 1800).
- `test_pipeline.py`:
  - end-to-end + **incremental** (second run inserts only new rows; third inserts 0; no duplicate IDs; **aggregates reconcile with the fact table**);
  - bridge: volume + price/mix = delta, and the worst segment is East/Electronics (the planted problem is found);
  - security: East manager sees only East in both views; unknown/injection-style user ids raise `PermissionError`.

---
## Part 4 - Walk-through of one run (what happens when you type the command)
`python -m bpd.pipeline --generate --full-refresh`
1. `-m bpd.pipeline` runs `pipeline.py` as a module so `from bpd import ...` works.
2. Raw CSVs generated (~55,000 messy order rows).
3. `clean` removes ~545 duplicates, 198 impossible quantities, 3,284 cancelled; fixes 2,756 dates, 1,028 prices, 565 missing regions -> ~50,977 clean rows.
4. DB file deleted (full refresh) and rebuilt; dimensions upserted; all facts inserted (watermark empty).
5. `agg_monthly` built for all months (about 460 rows) - this is what makes the dashboard fast.
6. System RLS applied, insights written to `insights/SO_WHAT.md`.
7. Run logged. Total about 4 seconds.

---
## Part 5 - Questions a novice might be asked (with answers)
- **Why not just use Excel?** Not repeatable, no audit trail, breaks at scale, can't enforce security.
- **Why pandas for cleaning but SQL for KPIs?** Pandas is flexible for messy text/dates; SQL is the standard, portable, fast language for aggregating and is what analysts and BI tools share.
- **What is `if __name__ == "__main__"`?** Code under it runs only when the file is executed directly, not when imported.
- **What does `dtype=str` do?** Reads all columns as text so pandas doesn't guess and destroy information.
- **What does `errors="coerce"` do?** Turns unparseable values into NaN/NaT instead of crashing, so we can count and drop them.
- **What is a CTE?** `WITH name AS (SELECT ...)`: a named temporary result that makes long queries readable.
- **What is a window function?** A calculation across neighbouring rows without collapsing them (`LAG`).
- **Why `LEFT JOIN` + `COALESCE`?** A region/category may exist in only one period; we still want the row, with 0 for the missing side.
- **Why is there a lookback window?** Orders can arrive a day late; re-reading 3 days and ignoring duplicates catches them safely.
- **Why can't active customers be summed from `agg_monthly`?** The same customer could be counted in two groups; distinct counts are not additive, so that KPI reads the detail view.
- **Is the RLS secure?** For the demo, yes at the data layer; but the "login" is a dropdown. Real use needs SSO and server-side identity.
- **Why did overall revenue look fine but the dashboard still shows a problem?** Averages hide segments; the heatmap exposes East/Electronics (-70 %) and Central/Fashion (-30 %).
- **Dependencies between modules?** `config` <- everything; `clean` <- `pipeline`; `warehouse` <- `pipeline`; `security` <- `pipeline`, `dashboard`; `kpis` <- `insights`, `dashboard`; `insights` <- `pipeline`, `dashboard`. No circular imports.
