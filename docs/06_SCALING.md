# 6. Scalability notes

| Need | Implemented here | At bigger scale |
|---|---|---|
| Scheduled refresh | `refresh.py --every N`, GitHub Actions cron | Airflow / Dagster / dbt Cloud |
| Incremental loads | watermark + lookback + `INSERT OR IGNORE` | same pattern with MERGE; CDC from source |
| Speed | `agg_monthly` (pre-aggregated), indexes, Streamlit cache | materialized views, columnar warehouse (BigQuery/Snowflake/ClickHouse), partition by month |
| Row-level security | per-user TEMP VIEWS | PostgreSQL `CREATE POLICY`, Snowflake row access policies, Power BI/Tableau RLS |
| Monitoring | `etl_run_log`, quality report | alerts on failed runs, data-quality tests (Great Expectations / dbt tests) |
| Late data older than lookback | not handled | schedule a periodic full refresh |
| Multi-user concurrency | SQLite (single writer) | PostgreSQL or a cloud warehouse |
