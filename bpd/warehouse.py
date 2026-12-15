"""Step 2 - MODEL & LOAD: build the star schema inside SQLite and load it incrementally."""
from __future__ import annotations

import sqlite3
from datetime import datetime

import pandas as pd

from bpd import config

PIPELINE_NAME = "fact_sales"


def connect() -> sqlite3.Connection:
    config.WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript((config.SQL_DIR / "01_schema.sql").read_text())


def _rows(df: pd.DataFrame) -> list[tuple]:
    """DataFrame -> list of plain-Python tuples (sqlite3 cannot bind numpy types)."""
    return [tuple(v.item() if hasattr(v, "item") else v for v in row)
            for row in df.itertuples(index=False, name=None)]


def build_dim_date(start: str, end: str) -> pd.DataFrame:
    d = pd.DataFrame({"full": pd.date_range(start, end, freq="D")})
    return pd.DataFrame({
        "date_key": d.full.dt.strftime("%Y%m%d").astype(int),
        "full_date": d.full.dt.strftime("%Y-%m-%d"),
        "year": d.full.dt.year, "quarter": d.full.dt.quarter, "month": d.full.dt.month,
        "month_name": d.full.dt.strftime("%B"), "year_month": d.full.dt.strftime("%Y-%m"),
        "day_of_week": d.full.dt.dayofweek, "is_weekend": (d.full.dt.dayofweek >= 5).astype(int),
    })


def load_dimensions(conn: sqlite3.Connection, cleaned: dict) -> None:
    """UPSERT = insert new rows, update existing ones. Safe to run every time."""
    conn.executemany(
        "INSERT OR REPLACE INTO dim_date VALUES (?,?,?,?,?,?,?,?,?)",
        _rows(build_dim_date(config.DATE_DIM_START, config.DATE_DIM_END)),
    )
    conn.executemany(
        """INSERT INTO dim_region(region_id, region_name, manager) VALUES (?,?,?)
           ON CONFLICT(region_id) DO UPDATE SET region_name=excluded.region_name, manager=excluded.manager""",
        _rows(cleaned["regions"][["region_id", "region_name", "manager"]]),
    )
    conn.executemany(
        """INSERT INTO dim_product(product_id, product_name, category, list_price, unit_cost) VALUES (?,?,?,?,?)
           ON CONFLICT(product_id) DO UPDATE SET product_name=excluded.product_name,
             category=excluded.category, list_price=excluded.list_price, unit_cost=excluded.unit_cost""",
        _rows(cleaned["products"][["product_id", "product_name", "category", "list_price", "unit_cost"]]),
    )
    region_map = pd.read_sql("SELECT region_id, region_key FROM dim_region", conn)
    cust = cleaned["customers"].merge(region_map, on="region_id", how="left")
    conn.executemany(
        """INSERT INTO dim_customer(customer_id, segment, region_key, signup_date) VALUES (?,?,?,?)
           ON CONFLICT(customer_id) DO UPDATE SET segment=excluded.segment,
             region_key=excluded.region_key, signup_date=excluded.signup_date""",
        _rows(cust[["customer_id", "segment", "region_key", "signup_date"]]),
    )


def get_watermark(conn: sqlite3.Connection) -> str | None:
    row = conn.execute("SELECT last_order_date FROM etl_watermark WHERE pipeline=?", (PIPELINE_NAME,)).fetchone()
    return row[0] if row else None


def load_fact_incremental(conn: sqlite3.Connection, fact: pd.DataFrame) -> tuple[int, str]:
    """Insert only NEW orders. Returns (rows_inserted, since_month_to_rebuild)."""
    wm = get_watermark(conn)
    if wm:
        cutoff = (pd.Timestamp(wm) - pd.Timedelta(days=config.LOOKBACK_DAYS)).strftime("%Y-%m-%d")
        fact = fact[fact["order_date"] >= cutoff]
        since_month = cutoff[:7]
    else:
        since_month = "0000-00"                      # first load: rebuild everything

    if fact.empty:
        return 0, since_month

    keys = {
        "region": pd.read_sql("SELECT region_id, region_key FROM dim_region", conn),
        "product": pd.read_sql("SELECT product_id, product_key FROM dim_product", conn),
        "customer": pd.read_sql("SELECT customer_id, customer_key FROM dim_customer", conn),
    }
    f = (fact.merge(keys["region"], on="region_id").merge(keys["product"], on="product_id")
             .merge(keys["customer"], on="customer_id"))
    f["date_key"] = f["order_date"].str.replace("-", "").astype(int)
    cols = ["order_id", "date_key", "product_key", "region_key", "customer_key", "quantity", "unit_price",
            "discount_pct", "gross_revenue", "discount_amount", "revenue", "cost", "gross_profit"]

    before = conn.total_changes
    conn.executemany(f"INSERT OR IGNORE INTO fact_sales({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                     _rows(f[cols]))
    inserted = conn.total_changes - before          # OR IGNORE skips rows already present

    new_wm = max(fact["order_date"].max(), wm or "")
    conn.execute(
        """INSERT INTO etl_watermark(pipeline, last_order_date, updated_at) VALUES (?,?,?)
           ON CONFLICT(pipeline) DO UPDATE SET last_order_date=excluded.last_order_date, updated_at=excluded.updated_at""",
        (PIPELINE_NAME, new_wm, datetime.now().isoformat(timespec="seconds")),
    )
    return inserted, since_month


def refresh_aggregates(conn: sqlite3.Connection, since_month: str) -> None:
    """Delete + rebuild only the affected months of the materialized table."""
    conn.execute("DELETE FROM agg_monthly WHERE year_month >= ?", (since_month,))
    conn.execute((config.SQL_DIR / "02_agg_monthly.sql").read_text(), {"since_month": since_month})


def log_run(conn, started, status, rows_cleaned, rows_inserted, message="") -> None:
    conn.execute(
        "INSERT INTO etl_run_log(started_at, finished_at, status, rows_cleaned, rows_inserted, message) VALUES (?,?,?,?,?,?)",
        (started, datetime.now().isoformat(timespec="seconds"), status, rows_cleaned, rows_inserted, message),
    )
