"""Row-level security (RLS).

SQLite has no CREATE POLICY like PostgreSQL, so we imitate it: for each user's
database connection we create TEMP VIEWS that only contain the rows that user
may see. Every dashboard query reads the views (v_*), never the base tables,
so a regional manager can't see other regions even if the dashboard code has a bug.
"""
from __future__ import annotations

import sqlite3

from bpd import config


def allowed_regions(conn: sqlite3.Connection, user_id: str) -> list[str]:
    all_regions = [r[0] for r in conn.execute("SELECT region_name FROM dim_region ORDER BY region_name")]
    if user_id == config.SYSTEM_USER:
        return all_regions
    if user_id not in config.USERS:                   # deny by default
        raise PermissionError(f"Unknown user: {user_id!r}")
    rule = config.USERS[user_id]["regions"]
    return all_regions if rule == "ALL" else [r for r in rule if r in all_regions]


def apply_rls(conn: sqlite3.Connection, user_id: str) -> list[str]:
    regions = allowed_regions(conn, user_id)
    # values come from dim_region (allow-list), never from user input; still quote defensively
    in_list = ", ".join("'" + r.replace("'", "''") + "'" for r in regions) or "NULL"
    for v in ("v_agg_monthly", "v_sales_detail"):
        conn.execute(f"DROP VIEW IF EXISTS temp.{v}")
    conn.execute(f"CREATE TEMP VIEW v_agg_monthly AS SELECT * FROM main.agg_monthly WHERE region_name IN ({in_list})")
    conn.execute(f"""
        CREATE TEMP VIEW v_sales_detail AS
        SELECT f.order_id, d.full_date, d.year_month, r.region_name, p.product_name, p.category,
               c.segment, f.customer_key, f.quantity, f.gross_revenue, f.discount_amount,
               f.revenue, f.cost, f.gross_profit
        FROM main.fact_sales f
        JOIN main.dim_date d     ON d.date_key    = f.date_key
        JOIN main.dim_region r   ON r.region_key  = f.region_key
        JOIN main.dim_product p  ON p.product_key = f.product_key
        JOIN main.dim_customer c ON c.customer_key = f.customer_key
        WHERE r.region_name IN ({in_list})""")
    return regions
