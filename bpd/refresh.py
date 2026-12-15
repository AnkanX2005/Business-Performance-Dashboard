"""Scheduled refresh: run the pipeline once, or forever every N minutes.

Production alternatives: cron, Airflow, or the GitHub Actions file in .github/workflows.
"""
from __future__ import annotations

import argparse
import logging
import time

from bpd.pipeline import run_pipeline

log = logging.getLogger("bpd.refresh")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Scheduled refresh runner")
    ap.add_argument("--once", action="store_true", help="run one refresh and exit")
    ap.add_argument("--every", type=int, default=60, help="minutes between refreshes")
    a = ap.parse_args()
    while True:
        try:
            log.info("Refresh finished: %s", run_pipeline())
        except Exception:                       # keep the scheduler alive; the failure is in etl_run_log
            log.exception("Refresh failed")
        if a.once:
            break
        time.sleep(a.every * 60)


if __name__ == "__main__":
    main()
