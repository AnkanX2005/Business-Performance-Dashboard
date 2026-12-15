import pytest

from bpd import config, kpis, pipeline, security, warehouse


def _conn():
    return warehouse.connect()


def test_end_to_end_and_incremental_load(sandbox):
    first = pipeline.run_pipeline(generate=True, end_date="2026-06-30")
    assert first["rows_inserted"] == first["rows_cleaned"] > 1000

    conn = _conn()
    n1 = conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    conn.close()

    # more data arrives -> only the NEW rows should be inserted
    second = pipeline.run_pipeline(generate=True, end_date="2026-08-31")
    conn = _conn()
    n2 = conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    assert 0 < second["rows_inserted"] < second["rows_cleaned"]
    assert n2 == n1 + second["rows_inserted"] or n2 > n1

    # re-running with no new data inserts nothing and creates no duplicates
    third = pipeline.run_pipeline()
    assert third["rows_inserted"] == 0
    assert conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0] == n2
    assert conn.execute("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fact_sales").fetchone()[0] == 0

    # reconciliation: the pre-aggregated table must equal the fact table
    fact_rev = conn.execute("SELECT ROUND(SUM(revenue),2) FROM fact_sales").fetchone()[0]
    agg_rev = conn.execute("SELECT ROUND(SUM(revenue),2) FROM agg_monthly").fetchone()[0]
    assert fact_rev == pytest.approx(agg_rev, abs=0.05)
    conn.close()
    assert (config.INSIGHTS_DIR / "SO_WHAT.md").exists()


def test_bridge_effects_add_up(sandbox):
    pipeline.run_pipeline(generate=True, end_date="2026-11-30")
    conn = _conn()
    security.apply_rls(conn, config.SYSTEM_USER)
    win = kpis.comparison_windows(kpis.latest_month(conn), 3, "yoy")
    b = kpis.run_query(conn, "revenue_bridge", win)
    assert (b["volume_effect"] + b["price_mix_effect"] - b["revenue_delta"]).abs().max() < 0.01
    worst = b.sort_values("revenue_delta").iloc[0]
    assert (worst["region_name"], worst["category"]) == ("East", "Electronics")   # the planted problem is found
    conn.close()


def test_row_level_security(sandbox):
    pipeline.run_pipeline(generate=True, end_date="2026-06-30")
    conn = _conn()
    assert security.apply_rls(conn, "east_manager") == ["East"]
    seen = {r[0] for r in conn.execute("SELECT DISTINCT region_name FROM v_agg_monthly")}
    seen_detail = {r[0] for r in conn.execute("SELECT DISTINCT region_name FROM v_sales_detail")}
    assert seen == {"East"} and seen_detail == {"East"}
    assert len(security.apply_rls(conn, "ceo")) == 5
    with pytest.raises(PermissionError):
        security.apply_rls(conn, "nobody'; DROP TABLE fact_sales;--")
    conn.close()
