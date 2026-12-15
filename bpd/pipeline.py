"""Orchestrator: runs clean -> load -> aggregate -> insights in the right order."""
from __future__ import annotations

import argparse
import logging
from datetime import datetime

from bpd import clean, config, generate_data, insights, security, warehouse

log = logging.getLogger("bpd.pipeline")


def run_pipeline(full_refresh: bool = False, generate: bool = False, end_date: str | None = None) -> dict:
    started = datetime.now().isoformat(timespec="seconds")
    if generate or not (config.RAW_DIR / "orders.csv").exists():
        log.info("Generating raw data ...")
        generate_data.main(end_date)

    log.info("Cleaning ...")
    cleaned = clean.clean_all(clean.load_raw())
    clean.save_processed(cleaned)
    rows_cleaned = cleaned["report"]["rows_clean"]

    if full_refresh and config.DB_PATH.exists():
        config.DB_PATH.unlink()

    conn = warehouse.connect()
    try:
        warehouse.init_schema(conn)
        warehouse.load_dimensions(conn, cleaned)
        inserted, since_month = warehouse.load_fact_incremental(conn, cleaned["fact_orders"])
        warehouse.refresh_aggregates(conn, since_month)
        warehouse.log_run(conn, started, "success", rows_cleaned, inserted)
        conn.commit()

        security.apply_rls(conn, config.SYSTEM_USER)
        config.INSIGHTS_DIR.mkdir(parents=True, exist_ok=True)
        (config.INSIGHTS_DIR / "SO_WHAT.md").write_text(insights.generate_insights(conn), encoding="utf-8")
    except Exception as exc:
        conn.rollback()
        warehouse.log_run(conn, started, "failed", rows_cleaned, 0, str(exc)[:500])
        conn.commit()
        raise
    finally:
        conn.close()

    summary = {"rows_cleaned": rows_cleaned, "rows_inserted": inserted, "rebuilt_from_month": since_month}
    log.info("Done: %s", summary)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Run the BPD pipeline")
    ap.add_argument("--generate", action="store_true", help="regenerate raw data first")
    ap.add_argument("--full-refresh", action="store_true", help="delete the warehouse and rebuild")
    ap.add_argument("--end-date", default=None)
    a = ap.parse_args()
    print(run_pipeline(a.full_refresh, a.generate, a.end_date))
