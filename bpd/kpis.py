"""KPI layer: runs the named SQL files in sql/queries and does tiny bits of period maths."""
from __future__ import annotations

import sqlite3

import pandas as pd

from bpd import config


def load_sql(name: str) -> str:
    return (config.SQL_DIR / "queries" / f"{name}.sql").read_text()


def run_query(conn: sqlite3.Connection, name: str, params: dict | None = None) -> pd.DataFrame:
    return pd.read_sql_query(load_sql(name), conn, params=params or {})


def latest_month(conn: sqlite3.Connection) -> str | None:
    return conn.execute("SELECT MAX(year_month) FROM v_agg_monthly").fetchone()[0]


def shift_month(year_month: str, n: int) -> str:
    return str(pd.Period(year_month, "M") + n)


def comparison_windows(latest: str, months: int = 3, mode: str = "previous") -> dict[str, str]:
    """'previous' = the N months just before; 'yoy' = the same N months one year earlier."""
    cur_to, cur_from = latest, shift_month(latest, -(months - 1))
    if mode == "yoy":
        prev_from, prev_to = shift_month(cur_from, -12), shift_month(cur_to, -12)
    else:
        prev_to = shift_month(cur_from, -1)
        prev_from = shift_month(prev_to, -(months - 1))
    return {"cur_from": cur_from, "cur_to": cur_to, "prev_from": prev_from, "prev_to": prev_to}


def pct_change(cur: float, prev: float) -> float | None:
    return None if not prev else (cur - prev) / prev * 100


def headline(bridge: pd.DataFrame) -> dict[str, float]:
    """Roll the bridge up to company-level KPIs for both periods."""
    s = bridge.sum(numeric_only=True)
    out = {}
    for p in ("cur", "prev"):
        rev, orders = s[f"{p}_revenue"], s[f"{p}_orders"]
        out[f"{p}_revenue"] = rev
        out[f"{p}_orders"] = orders
        out[f"{p}_margin_pct"] = s[f"{p}_gross_profit"] / rev * 100 if rev else 0.0
        out[f"{p}_aov"] = rev / orders if orders else 0.0
        out[f"{p}_discount_pct"] = s[f"{p}_discount"] / s[f"{p}_gross_revenue"] * 100 if s[f"{p}_gross_revenue"] else 0.0
    return out
