"""
Main Pipeline Orchestrator
===========================
Runs the complete e-commerce analytics pipeline in order:

  Step 1 → Generate synthetic data  (data/raw/*.csv)
  Step 2 → Load into SQLite DB      (data/ecommerce.db)
  Step 3 → Run SQL transformations  (staging → intermediate → marts)
  Step 4 → Data quality checks      (data/exports/data_quality_report.csv)
  Step 5 → Build dashboards         (data/exports/analytics_dashboard.xlsx)
                                    (data/exports/powerbi_export.xlsx)
                                    (data/exports/charts/*.png)

Usage
-----
  python main.py              # full pipeline
  python main.py --skip-gen   # skip data generation (use existing CSVs)
  python main.py --only-dash  # only regenerate dashboard from existing DB
"""

import argparse
import pathlib
import sys
import time
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from src.logger import get_logger

log = get_logger("main")


def _banner(text: str) -> None:
    width = 64
    log.info("=" * width)
    log.info(f"  {text}")
    log.info("=" * width)


def _step(n: int, name: str) -> None:
    log.info(f"\n{'─' * 64}")
    log.info(f"  STEP {n}: {name}")
    log.info(f"{'─' * 64}")


def run_pipeline(skip_gen: bool = False, only_dash: bool = False) -> None:
    start = time.time()
    _banner(f"E-COMMERCE ANALYTICS PIPELINE  |  {datetime.now():%Y-%m-%d %H:%M}")

    # ── Import here (after path is set) ──────────────────────────────────────
    from config.settings import DB_PATH, EXPORTS_DIR
    from src.ingestion.data_generator import run as generate_data
    from src.ingestion.db_loader import run as load_to_db, get_connection
    from src.transformation.models import run as transform
    from src.quality.checks import run as quality_check
    from src.dashboard.generator import run as build_dashboard

    conn = None

    # ── Step 1: Generate data ─────────────────────────────────────────────────
    if not skip_gen and not only_dash:
        _step(1, "Data Generation")
        dataframes = generate_data()
    else:
        log.info("⏭  Skipping data generation (--skip-gen / --only-dash flag set).")
        dataframes = {}

    # ── Step 2: Load to DB ────────────────────────────────────────────────────
    if not only_dash:
        _step(2, "Load to SQLite Database")
        conn = load_to_db(dataframes)
    else:
        log.info("⏭  Skipping DB load — connecting to existing DB.")
        conn = get_connection()

    # ── Step 3: Transform ─────────────────────────────────────────────────────
    if not only_dash:
        _step(3, "SQL Transformations (Staging → Intermediate → Marts)")
        mart_dfs = transform(conn)
    else:
        log.info("⏭  Skipping transform — loading marts from existing DB.")
        import sqlite3
        import pandas as pd
        mart_dfs = {}
        table_map = {
            "fct_orders":          "mart_fct_orders",
            "dim_customers":       "mart_dim_customers",
            "revenue_daily":       "mart_revenue_daily",
            "revenue_by_category": "mart_revenue_by_category",
            "cohort_retention":    "mart_cohort_retention",
            "payment_summary":     "mart_payment_summary",
            "top_products":        "mart_top_products",
        }
        for key, tbl in table_map.items():
            try:
                mart_dfs[key] = pd.read_sql_query(f"SELECT * FROM {tbl}", conn)
            except Exception:
                mart_dfs[key] = pd.DataFrame()

    # ── Step 4: Quality Checks ────────────────────────────────────────────────
    if not only_dash:
        _step(4, "Data Quality Checks")
        quality_df = quality_check(conn)
        passed = (quality_df["Status"] == "PASS").sum()
        failed = (quality_df["Status"] == "FAIL").sum()
        log.info(f"  Quality: {passed} passed | {failed} failed")
    else:
        log.info("⏭  Skipping quality checks.")

    # ── Step 5: Dashboard ─────────────────────────────────────────────────────
    _step(5, "Dashboard & Export Generation")
    build_dashboard(conn, mart_dfs)

    # ── Summary ───────────────────────────────────────────────────────────────
    elapsed = time.time() - start
    _banner(f"PIPELINE COMPLETE  |  {elapsed:.1f}s elapsed")
    log.info("")
    log.info("  OUTPUT FILES")
    log.info(f"  {'─' * 50}")
    log.info(f"  Database        : data/ecommerce.db")
    log.info(f"  Raw CSVs        : data/raw/")
    log.info(f"  Processed CSVs  : data/processed/")
    log.info(f"  Excel Dashboard : data/exports/analytics_dashboard.xlsx")
    log.info(f"  Power BI Export : data/exports/powerbi_export.xlsx")
    log.info(f"  Charts (PNG)    : data/exports/charts/")
    log.info(f"  Quality Report  : data/exports/data_quality_report.csv")
    log.info(f"  Pipeline Log    : logs/pipeline.log")
    log.info("")
    log.info("  NEXT STEP: Open Power BI Desktop and import")
    log.info("            data/exports/powerbi_export.xlsx")
    log.info("=" * 64)

    if conn:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="E-Commerce Analytics Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                 Run full pipeline
  python main.py --skip-gen      Skip data generation
  python main.py --only-dash     Rebuild dashboard only
        """,
    )
    parser.add_argument(
        "--skip-gen", action="store_true",
        help="Skip data generation; use existing CSVs in data/raw/",
    )
    parser.add_argument(
        "--only-dash", action="store_true",
        help="Only regenerate dashboard from existing database",
    )
    args = parser.parse_args()
    run_pipeline(skip_gen=args.skip_gen, only_dash=args.only_dash)


if __name__ == "__main__":
    main()
