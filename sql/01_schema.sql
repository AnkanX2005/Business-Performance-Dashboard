-- STAR SCHEMA: one fact table (events/numbers) surrounded by dimension tables (descriptions).
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS dim_date (
    date_key     INTEGER PRIMARY KEY,           -- 20260315
    full_date    TEXT    NOT NULL UNIQUE,       -- '2026-03-15'
    year         INTEGER NOT NULL,
    quarter      INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    month_name   TEXT    NOT NULL,
    year_month   TEXT    NOT NULL,              -- '2026-03'  (the key we group by)
    day_of_week  INTEGER NOT NULL,              -- 0 = Monday
    is_weekend   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_region (
    region_key   INTEGER PRIMARY KEY AUTOINCREMENT,   -- surrogate key (warehouse-owned)
    region_id    TEXT NOT NULL UNIQUE,                -- natural key (source system)
    region_name  TEXT NOT NULL,
    manager      TEXT
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_key  INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id   TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL,
    list_price   REAL NOT NULL,
    unit_cost    REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id  TEXT NOT NULL UNIQUE,
    segment      TEXT NOT NULL,
    region_key   INTEGER REFERENCES dim_region(region_key),
    signup_date  TEXT
);

CREATE TABLE IF NOT EXISTS fact_sales (              -- grain: ONE ROW PER ORDER LINE
    order_id        TEXT PRIMARY KEY,                -- uniqueness makes reloads safe
    date_key        INTEGER NOT NULL REFERENCES dim_date(date_key),
    product_key     INTEGER NOT NULL REFERENCES dim_product(product_key),
    region_key      INTEGER NOT NULL REFERENCES dim_region(region_key),
    customer_key    INTEGER NOT NULL REFERENCES dim_customer(customer_key),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    unit_price      REAL    NOT NULL,
    discount_pct    REAL    NOT NULL,
    gross_revenue   REAL    NOT NULL,
    discount_amount REAL    NOT NULL,
    revenue         REAL    NOT NULL,                -- net revenue after discount
    cost            REAL    NOT NULL,
    gross_profit    REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_fact_date    ON fact_sales(date_key);
CREATE INDEX IF NOT EXISTS ix_fact_region  ON fact_sales(region_key);
CREATE INDEX IF NOT EXISTS ix_fact_product ON fact_sales(product_key);

-- Pre-aggregated ("materialized") table: dashboards read THIS, not millions of fact rows.
CREATE TABLE IF NOT EXISTS agg_monthly (
    year_month      TEXT    NOT NULL,
    region_name     TEXT    NOT NULL,
    category        TEXT    NOT NULL,
    orders          INTEGER NOT NULL,
    units           INTEGER NOT NULL,
    gross_revenue   REAL    NOT NULL,
    discount_amount REAL    NOT NULL,
    revenue         REAL    NOT NULL,
    cost            REAL    NOT NULL,
    gross_profit    REAL    NOT NULL,
    PRIMARY KEY (year_month, region_name, category)
);

-- Operational tables: watermark (incremental loads) and run history (monitoring).
CREATE TABLE IF NOT EXISTS etl_watermark (
    pipeline        TEXT PRIMARY KEY,
    last_order_date TEXT,
    updated_at      TEXT
);
CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at    TEXT, finished_at TEXT, status TEXT,
    rows_cleaned  INTEGER, rows_inserted INTEGER, message TEXT
);
