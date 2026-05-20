"""
Data Quality Checks
===================
Runs rule-based quality assertions on every layer of the pipeline.
Produces a QA report in data/exports/data_quality_report.xlsx.
"""

import pathlib
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import datetime
from typing import List

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))

from config.settings import EXPORTS_DIR
from src.logger import get_logger

log = get_logger("quality")


# ── Data structures ───────────────────────────────────────────────────────────

@dataclass
class CheckResult:
    layer:       str
    table:       str
    check_name:  str
    status:      str          # "PASS" | "FAIL" | "WARN"
    detail:      str
    rows_checked: int = 0
    rows_failed:  int = 0


# ── Individual checks ─────────────────────────────────────────────────────────

def check_row_count(
    conn: sqlite3.Connection,
    table: str,
    layer: str,
    min_rows: int = 1,
) -> CheckResult:
    try:
        cur  = conn.execute(f"SELECT COUNT(*) FROM {table}")
        cnt  = cur.fetchone()[0]
        ok   = cnt >= min_rows
        return CheckResult(
            layer=layer, table=table, check_name="row_count",
            status="PASS" if ok else "FAIL",
            detail=f"{cnt:,} rows (min {min_rows:,})",
            rows_checked=cnt,
        )
    except Exception as exc:
        return CheckResult(layer=layer, table=table, check_name="row_count",
                           status="FAIL", detail=str(exc))


def check_null_pk(
    conn: sqlite3.Connection,
    table: str,
    pk_col: str,
    layer: str,
) -> CheckResult:
    try:
        sql  = f"SELECT COUNT(*) FROM {table} WHERE {pk_col} IS NULL"
        nulls = conn.execute(sql).fetchone()[0]
        total = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return CheckResult(
            layer=layer, table=table,
            check_name=f"null_pk ({pk_col})",
            status="PASS" if nulls == 0 else "FAIL",
            detail=f"{nulls} null primary keys found",
            rows_checked=total, rows_failed=nulls,
        )
    except Exception as exc:
        return CheckResult(layer=layer, table=table,
                           check_name=f"null_pk ({pk_col})",
                           status="FAIL", detail=str(exc))


def check_unique(
    conn: sqlite3.Connection,
    table: str,
    col: str,
    layer: str,
) -> CheckResult:
    try:
        total  = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        unique = conn.execute(
            f"SELECT COUNT(DISTINCT {col}) FROM {table}"
        ).fetchone()[0]
        dupes  = total - unique
        return CheckResult(
            layer=layer, table=table,
            check_name=f"unique ({col})",
            status="PASS" if dupes == 0 else "WARN",
            detail=f"{dupes} duplicate values in '{col}'",
            rows_checked=total, rows_failed=dupes,
        )
    except Exception as exc:
        return CheckResult(layer=layer, table=table,
                           check_name=f"unique ({col})",
                           status="FAIL", detail=str(exc))


def check_positive_values(
    conn: sqlite3.Connection,
    table: str,
    col: str,
    layer: str,
) -> CheckResult:
    try:
        total  = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        negs   = conn.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {col} <= 0"
        ).fetchone()[0]
        return CheckResult(
            layer=layer, table=table,
            check_name=f"positive ({col})",
            status="PASS" if negs == 0 else "FAIL",
            detail=f"{negs} non-positive values in '{col}'",
            rows_checked=total, rows_failed=negs,
        )
    except Exception as exc:
        return CheckResult(layer=layer, table=table,
                           check_name=f"positive ({col})",
                           status="FAIL", detail=str(exc))


def check_accepted_values(
    conn: sqlite3.Connection,
    table: str,
    col: str,
    accepted: List[str],
    layer: str,
) -> CheckResult:
    try:
        placeholders = ",".join(f"'{v}'" for v in accepted)
        total   = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        invalid = conn.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {col} NOT IN ({placeholders})"
        ).fetchone()[0]
        return CheckResult(
            layer=layer, table=table,
            check_name=f"accepted_values ({col})",
            status="PASS" if invalid == 0 else "FAIL",
            detail=f"{invalid} rows with invalid '{col}'",
            rows_checked=total, rows_failed=invalid,
        )
    except Exception as exc:
        return CheckResult(layer=layer, table=table,
                           check_name=f"accepted_values ({col})",
                           status="FAIL", detail=str(exc))


def check_referential_integrity(
    conn: sqlite3.Connection,
    child_table: str,
    child_col: str,
    parent_table: str,
    parent_col: str,
    layer: str,
) -> CheckResult:
    try:
        total   = conn.execute(f"SELECT COUNT(*) FROM {child_table}").fetchone()[0]
        orphans = conn.execute(f"""
            SELECT COUNT(*) FROM {child_table} c
            WHERE c.{child_col} NOT IN (
                SELECT p.{parent_col} FROM {parent_table} p
            )
        """).fetchone()[0]
        return CheckResult(
            layer=layer, table=child_table,
            check_name=f"FK {child_col} → {parent_table}.{parent_col}",
            status="PASS" if orphans == 0 else "FAIL",
            detail=f"{orphans} orphaned rows",
            rows_checked=total, rows_failed=orphans,
        )
    except Exception as exc:
        return CheckResult(layer=layer, table=child_table,
                           check_name=f"FK {child_col} → {parent_table}.{parent_col}",
                           status="FAIL", detail=str(exc))


def check_date_range(
    conn: sqlite3.Connection,
    table: str,
    date_col: str,
    layer: str,
    start: str = "2020-01-01",
    end:   str = "2025-12-31",
) -> CheckResult:
    try:
        total   = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        invalid = conn.execute(f"""
            SELECT COUNT(*) FROM {table}
            WHERE {date_col} IS NOT NULL
              AND (DATE({date_col}) < '{start}' OR DATE({date_col}) > '{end}')
        """).fetchone()[0]
        return CheckResult(
            layer=layer, table=table,
            check_name=f"date_range ({date_col})",
            status="PASS" if invalid == 0 else "WARN",
            detail=f"{invalid} rows outside [{start}, {end}]",
            rows_checked=total, rows_failed=invalid,
        )
    except Exception as exc:
        return CheckResult(layer=layer, table=table,
                           check_name=f"date_range ({date_col})",
                           status="FAIL", detail=str(exc))


# ── Test suite ────────────────────────────────────────────────────────────────

def run_all_checks(conn: sqlite3.Connection) -> List[CheckResult]:
    results: List[CheckResult] = []

    # ── Raw layer ─────────────────────────────────────────────────────────────
    for t, pk in [("customers","customer_id"),("products","product_id"),
                  ("orders","order_id"),("order_items","item_id"),("payments","payment_id")]:
        results.append(check_row_count(conn, t, "raw", min_rows=100))
        results.append(check_null_pk(conn, t, pk, "raw"))

    results.append(check_positive_values(conn, "products",    "price",     "raw"))
    results.append(check_positive_values(conn, "order_items", "unit_price","raw"))
    results.append(check_positive_values(conn, "order_items", "quantity",  "raw"))
    results.append(check_accepted_values(conn, "orders", "status",
        ["delivered","shipped","processing","cancelled","returned"], "raw"))
    results.append(check_accepted_values(conn, "payments", "payment_method",
        ["credit_card","debit_card","paypal","bank_transfer","cash_on_delivery"], "raw"))
    results.append(check_referential_integrity(conn, "orders",      "customer_id", "customers","customer_id","raw"))
    results.append(check_referential_integrity(conn, "order_items", "order_id",    "orders",   "order_id",   "raw"))
    results.append(check_referential_integrity(conn, "order_items", "product_id",  "products", "product_id", "raw"))
    results.append(check_referential_integrity(conn, "payments",    "order_id",    "orders",   "order_id",   "raw"))

    # ── Staging layer ─────────────────────────────────────────────────────────
    for t, pk in [("stg_customers","customer_id"),("stg_products","product_id"),
                  ("stg_orders","order_id"),("stg_order_items","item_id"),("stg_payments","payment_id")]:
        results.append(check_row_count(conn, t, "staging", min_rows=100))
        results.append(check_null_pk(conn, t, pk, "staging"))

    results.append(check_positive_values(conn, "stg_products",    "margin_pct",  "staging"))
    results.append(check_date_range(conn, "stg_orders", "order_date", "staging"))
    results.append(check_unique(conn,     "stg_customers", "email",  "staging"))

    # ── Mart layer ────────────────────────────────────────────────────────────
    for t in ["mart_fct_orders","mart_dim_customers","mart_revenue_daily",
              "mart_revenue_by_category","mart_cohort_retention","mart_top_products"]:
        results.append(check_row_count(conn, t, "mart", min_rows=1))

    results.append(check_positive_values(conn, "mart_revenue_daily", "total_revenue", "mart"))

    return results


# ── Reporter ──────────────────────────────────────────────────────────────────

def generate_report(results: List[CheckResult]) -> pd.DataFrame:
    rows = []
    for r in results:
        rows.append({
            "Layer":         r.layer,
            "Table":         r.table,
            "Check":         r.check_name,
            "Status":        r.status,
            "Detail":        r.detail,
            "Rows Checked":  r.rows_checked,
            "Rows Failed":   r.rows_failed,
            "Run At":        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })
    df = pd.DataFrame(rows)

    # Console summary
    total   = len(df)
    passed  = (df["Status"] == "PASS").sum()
    warned  = (df["Status"] == "WARN").sum()
    failed  = (df["Status"] == "FAIL").sum()

    log.info("── Data Quality Summary ─────────────────────")
    log.info(f"  Total checks : {total}")
    log.info(f"  ✅ PASS      : {passed}")
    log.info(f"  ⚠️  WARN      : {warned}")
    log.info(f"  ❌ FAIL      : {failed}")
    log.info("─────────────────────────────────────────────")

    if failed > 0:
        log.warning("FAILED CHECKS:")
        for _, row in df[df["Status"] == "FAIL"].iterrows():
            log.warning(f"  [{row['Layer']}] {row['Table']} → {row['Check']}: {row['Detail']}")

    return df


def save_report(df: pd.DataFrame) -> pathlib.Path:
    out = EXPORTS_DIR / "data_quality_report.csv"
    df.to_csv(out, index=False, encoding="utf-8")
    log.info(f"Quality report saved: {out}")
    return out


# ── Entry point ───────────────────────────────────────────────────────────────

def run(conn: sqlite3.Connection) -> pd.DataFrame:
    log.info("=" * 60)
    log.info("DATA QUALITY CHECKS STARTED")
    log.info("=" * 60)

    results = run_all_checks(conn)
    df      = generate_report(results)
    save_report(df)

    log.info("DATA QUALITY CHECKS COMPLETE ✓")
    return df


if __name__ == "__main__":
    from src.ingestion.db_loader import get_connection
    conn = get_connection()
    run(conn)
