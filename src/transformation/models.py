"""
SQL Transformation Models
=========================
Implements the dbt-style layered transformation logic entirely in Python +
SQLite.  Each function returns a pandas DataFrame AND persists the result
as a view/table in the database.

Layers
------
  staging      → clean, rename, cast, basic validation
  intermediate → business logic joins & derivations
  marts        → aggregated, dashboard-ready tables
"""

import pathlib
import sqlite3
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))

from config.settings import PROCESSED_DIR
from src.logger import get_logger

log = get_logger("transformer")


# ══════════════════════════════════════════════════════════════════════════════
# STAGING LAYER
# ══════════════════════════════════════════════════════════════════════════════

def stg_customers(conn: sqlite3.Connection) -> pd.DataFrame:
    """Clean customers: normalise names, flag active, add full_name."""
    sql = """
        SELECT
            customer_id,
            TRIM(UPPER(SUBSTR(first_name, 1, 1)) || LOWER(SUBSTR(first_name, 2))) AS first_name,
            TRIM(UPPER(SUBSTR(last_name,  1, 1)) || LOWER(SUBSTR(last_name,  2))) AS last_name,
            TRIM(UPPER(SUBSTR(first_name, 1, 1)) || LOWER(SUBSTR(first_name, 2)))
                || ' ' ||
            TRIM(UPPER(SUBSTR(last_name,  1, 1)) || LOWER(SUBSTR(last_name,  2))) AS full_name,
            LOWER(TRIM(email))      AS email,
            city,
            state,
            country,
            DATE(registration_date) AS registration_date,
            CAST(is_active AS INTEGER) AS is_active
        FROM customers
        WHERE customer_id IS NOT NULL
          AND email       IS NOT NULL
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "stg_customers", df)
    log.info(f"stg_customers: {len(df):,} rows")
    return df


def stg_products(conn: sqlite3.Connection) -> pd.DataFrame:
    """Clean products: add margin, validate price > 0."""
    sql = """
        SELECT
            product_id,
            TRIM(product_name)              AS product_name,
            category,
            ROUND(price, 2)                 AS price,
            ROUND(cost,  2)                 AS cost,
            ROUND(price - cost, 2)          AS gross_margin,
            ROUND((price - cost)/price, 4)  AS margin_pct,
            stock_qty,
            CAST(is_active AS INTEGER)      AS is_active
        FROM products
        WHERE product_id IS NOT NULL
          AND price > 0
          AND cost  > 0
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "stg_products", df)
    log.info(f"stg_products: {len(df):,} rows")
    return df


def stg_orders(conn: sqlite3.Connection) -> pd.DataFrame:
    """Clean orders: parse dates, derive order_year/month."""
    sql = """
        SELECT
            order_id,
            customer_id,
            DATE(order_date)                   AS order_date,
            STRFTIME('%Y', order_date)         AS order_year,
            STRFTIME('%m', order_date)         AS order_month,
            STRFTIME('%Y-%m', order_date)      AS order_ym,
            status,
            DATE(delivered_date)               AS delivered_date,
            CASE
                WHEN delivered_date IS NOT NULL AND order_date IS NOT NULL
                THEN CAST(
                    (JULIANDAY(delivered_date) - JULIANDAY(order_date))
                    AS INTEGER)
            END                                AS delivery_days,
            shipping_city,
            country,
            CASE WHEN status = 'delivered' THEN 1 ELSE 0 END AS is_delivered,
            CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END AS is_cancelled,
            CASE WHEN status = 'returned'  THEN 1 ELSE 0 END AS is_returned
        FROM orders
        WHERE order_id    IS NOT NULL
          AND customer_id IS NOT NULL
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "stg_orders", df)
    log.info(f"stg_orders: {len(df):,} rows")
    return df


def stg_order_items(conn: sqlite3.Connection) -> pd.DataFrame:
    """Clean order items: validate quantities, recalculate line totals."""
    sql = """
        SELECT
            item_id,
            order_id,
            product_id,
            CAST(quantity   AS INTEGER) AS quantity,
            ROUND(unit_price, 2)        AS unit_price,
            ROUND(discount,   4)        AS discount,
            ROUND(unit_price * quantity * (1 - discount), 2) AS line_total
        FROM order_items
        WHERE item_id    IS NOT NULL
          AND quantity   > 0
          AND unit_price > 0
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "stg_order_items", df)
    log.info(f"stg_order_items: {len(df):,} rows")
    return df


def stg_payments(conn: sqlite3.Connection) -> pd.DataFrame:
    """Clean payments."""
    sql = """
        SELECT
            payment_id,
            order_id,
            payment_method,
            DATE(payment_date) AS payment_date,
            status
        FROM payments
        WHERE payment_id IS NOT NULL
          AND order_id   IS NOT NULL
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "stg_payments", df)
    log.info(f"stg_payments: {len(df):,} rows")
    return df


# ══════════════════════════════════════════════════════════════════════════════
# INTERMEDIATE LAYER
# ══════════════════════════════════════════════════════════════════════════════

def int_orders_enriched(conn: sqlite3.Connection) -> pd.DataFrame:
    """Join orders + items + payments → one row per order with financials."""
    sql = """
        SELECT
            o.order_id,
            o.customer_id,
            o.order_date,
            o.order_year,
            o.order_month,
            o.order_ym,
            o.status,
            o.delivered_date,
            o.delivery_days,
            o.shipping_city,
            o.country,
            o.is_delivered,
            o.is_cancelled,
            o.is_returned,
            COALESCE(i.total_items,      0)    AS total_items,
            COALESCE(i.total_quantity,   0)    AS total_quantity,
            COALESCE(i.gross_revenue,    0.0)  AS gross_revenue,
            COALESCE(i.total_discount,   0.0)  AS total_discount,
            COALESCE(i.net_revenue,      0.0)  AS net_revenue,
            p.payment_method,
            p.payment_date,
            p.status AS payment_status
        FROM stg_orders o
        LEFT JOIN (
            SELECT
                order_id,
                COUNT(*)              AS total_items,
                SUM(quantity)         AS total_quantity,
                ROUND(SUM(unit_price * quantity), 2)          AS gross_revenue,
                ROUND(SUM(unit_price * quantity * discount),2) AS total_discount,
                ROUND(SUM(line_total), 2)                     AS net_revenue
            FROM stg_order_items
            GROUP BY order_id
        ) i ON o.order_id = i.order_id
        LEFT JOIN stg_payments p ON o.order_id = p.order_id
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "int_orders_enriched", df)
    log.info(f"int_orders_enriched: {len(df):,} rows")
    return df


def int_customer_orders(conn: sqlite3.Connection) -> pd.DataFrame:
    """Aggregate per-customer order history."""
    sql = """
        SELECT
            c.customer_id,
            c.full_name,
            c.email,
            c.city,
            c.country,
            c.registration_date,
            c.is_active,
            COUNT(o.order_id)              AS total_orders,
            SUM(o.net_revenue)             AS total_spent,
            ROUND(AVG(o.net_revenue), 2)   AS avg_order_value,
            MIN(o.order_date)              AS first_order_date,
            MAX(o.order_date)              AS last_order_date,
            SUM(o.is_delivered)            AS delivered_orders,
            SUM(o.is_cancelled)            AS cancelled_orders,
            SUM(o.is_returned)             AS returned_orders,
            ROUND(
                SUM(o.is_cancelled) * 1.0 / NULLIF(COUNT(o.order_id), 0), 4
            )                              AS cancellation_rate
        FROM stg_customers c
        LEFT JOIN int_orders_enriched o ON c.customer_id = o.customer_id
        GROUP BY c.customer_id, c.full_name, c.email, c.city, c.country,
                 c.registration_date, c.is_active
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "int_customer_orders", df)
    log.info(f"int_customer_orders: {len(df):,} rows")
    return df


# ══════════════════════════════════════════════════════════════════════════════
# MART LAYER
# ══════════════════════════════════════════════════════════════════════════════

def mart_fct_orders(conn: sqlite3.Connection) -> pd.DataFrame:
    """Fact table: one row per order, fully enriched. Dashboard-ready."""
    sql = """
        SELECT
            oe.*,
            c.full_name        AS customer_name,
            c.city             AS customer_city,
            c.country          AS customer_country,
            c.registration_date
        FROM int_orders_enriched oe
        JOIN stg_customers c ON oe.customer_id = c.customer_id
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "mart_fct_orders", df)
    _save_parquet_like_csv(df, "mart_fct_orders.csv")
    log.info(f"mart_fct_orders: {len(df):,} rows")
    return df


def mart_dim_customers(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Dimension table: one row per customer with LTV, RFM scores, churn flag.
    Uses Python for the windowed RFM logic SQLite can't do neatly.
    """
    df = pd.read_sql_query(
        "SELECT * FROM int_customer_orders", conn
    )

    # ── RFM Scoring ───────────────────────────────────────────────────────────
    ref_date = pd.Timestamp("2025-01-01")

    df["last_order_date"] = pd.to_datetime(df["last_order_date"], errors="coerce")
    df["recency_days"] = (ref_date - df["last_order_date"]).dt.days.fillna(9999).astype(int)

    # Quintile RFM scoring — compatible with pandas 1.5.x and 2.x
    # Use numpy percentile-based binning (avoids qcut edge cases on 32-bit)
    def _pct_score(series: pd.Series, ascending: bool = True) -> pd.Series:
        """Assign 1-5 score using percentile bins. No NaN issues."""
        vals   = series.fillna(0).values
        breaks = [np.percentile(vals, p) for p in [0, 20, 40, 60, 80, 100]]
        # Ensure strictly increasing breaks by adding tiny epsilon
        for i in range(1, len(breaks)):
            if breaks[i] <= breaks[i - 1]:
                breaks[i] = breaks[i - 1] + 1e-9
        labels = [1, 2, 3, 4, 5]
        scores = pd.cut(series.fillna(0), bins=breaks, labels=labels,
                        include_lowest=True)
        scores = scores.cat.codes + 1          # codes: 0-4  ->  1-5
        scores = scores.clip(1, 5)
        if not ascending:
            scores = 6 - scores
        return scores.astype(int)

    df["r_score"]  = _pct_score(df["recency_days"],  ascending=False)  # lower = better
    df["f_score"]  = _pct_score(df["total_orders"],  ascending=True)
    df["m_score"]  = _pct_score(df["total_spent"],   ascending=True)
    df["rfm_score"] = df["r_score"] + df["f_score"] + df["m_score"]

    # Segment
    def _segment(score: int) -> str:
        if score >= 13:  return "Champions"
        if score >= 10:  return "Loyal"
        if score >= 7:   return "Potential Loyal"
        if score >= 5:   return "At Risk"
        return "Lost"

    df["customer_segment"] = df["rfm_score"].apply(_segment)

    # Churn flag: no order in last 90 days of data window
    df["is_churned"] = (df["recency_days"] > 90).astype(int)

    # LTV estimate: avg_order_value × avg purchase frequency per year
    df["registration_date"] = pd.to_datetime(df["registration_date"], errors="coerce")
    df["tenure_years"] = (
        (ref_date - df["registration_date"]).dt.days / 365.25
    ).clip(lower=0.1)
    df["purchase_freq_yearly"] = df["total_orders"] / df["tenure_years"]
    df["ltv_estimate"] = (
        df["avg_order_value"] * df["purchase_freq_yearly"] * 2
    ).round(2)

    _persist(conn, "mart_dim_customers", df)
    _save_parquet_like_csv(df, "mart_dim_customers.csv")
    log.info(f"mart_dim_customers: {len(df):,} rows")
    return df


def mart_revenue_daily(conn: sqlite3.Connection) -> pd.DataFrame:
    """Daily revenue summary."""
    sql = """
        SELECT
            order_date,
            order_year,
            order_month,
            order_ym,
            COUNT(order_id)          AS total_orders,
            SUM(net_revenue)         AS total_revenue,
            ROUND(AVG(net_revenue),2) AS avg_order_value,
            SUM(is_delivered)        AS delivered_orders,
            SUM(is_cancelled)        AS cancelled_orders,
            SUM(total_items)         AS items_sold
        FROM mart_fct_orders
        WHERE status != 'cancelled'
        GROUP BY order_date, order_year, order_month, order_ym
        ORDER BY order_date
    """
    df = pd.read_sql_query(sql, conn)

    # 7-day and 30-day rolling averages
    df["rev_7d_ma"]  = df["total_revenue"].rolling(7,  min_periods=1).mean().round(2)
    df["rev_30d_ma"] = df["total_revenue"].rolling(30, min_periods=1).mean().round(2)

    _persist(conn, "mart_revenue_daily", df)
    _save_parquet_like_csv(df, "mart_revenue_daily.csv")
    log.info(f"mart_revenue_daily: {len(df):,} rows")
    return df


def mart_revenue_by_category(conn: sqlite3.Connection) -> pd.DataFrame:
    """Revenue and margin broken down by product category."""
    sql = """
        SELECT
            p.category,
            oe.order_year,
            oe.order_ym,
            COUNT(DISTINCT oe.order_id)  AS total_orders,
            SUM(i.quantity)              AS units_sold,
            ROUND(SUM(i.line_total), 2)  AS net_revenue,
            ROUND(SUM(i.line_total) - SUM(p.cost * i.quantity), 2) AS gross_profit,
            ROUND(
                (SUM(i.line_total) - SUM(p.cost * i.quantity)) /
                NULLIF(SUM(i.line_total), 0), 4
            )                            AS margin_pct
        FROM stg_order_items i
        JOIN stg_products     p  ON i.product_id = p.product_id
        JOIN int_orders_enriched oe ON i.order_id   = oe.order_id
        WHERE oe.status != 'cancelled'
        GROUP BY p.category, oe.order_year, oe.order_ym
        ORDER BY oe.order_ym, net_revenue DESC
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "mart_revenue_by_category", df)
    _save_parquet_like_csv(df, "mart_revenue_by_category.csv")
    log.info(f"mart_revenue_by_category: {len(df):,} rows")
    return df


def mart_cohort_retention(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Monthly cohort retention matrix.
    cohort_month = month of first purchase.
    period_number = months since cohort_month.
    """
    sql = """
        SELECT
            c.customer_id,
            STRFTIME('%Y-%m', c.first_order_date) AS cohort_month,
            o.order_ym                            AS order_month
        FROM int_customer_orders c
        JOIN int_orders_enriched  o ON c.customer_id = o.customer_id
        WHERE c.first_order_date IS NOT NULL
          AND o.status != 'cancelled'
    """
    df = pd.read_sql_query(sql, conn)

    if df.empty:
        return pd.DataFrame()

    df["cohort_month"] = pd.to_datetime(df["cohort_month"] + "-01")
    df["order_month"]  = pd.to_datetime(df["order_month"]  + "-01")
    df["period_number"] = (
        (df["order_month"].dt.year  - df["cohort_month"].dt.year) * 12 +
        (df["order_month"].dt.month - df["cohort_month"].dt.month)
    )

    cohort_size = (
        df.groupby("cohort_month")["customer_id"].nunique()
          .reset_index()
          .rename(columns={"customer_id": "cohort_size"})
    )

    retention = (
        df.groupby(["cohort_month", "period_number"])["customer_id"]
          .nunique()
          .reset_index()
          .rename(columns={"customer_id": "active_customers"})
    )

    retention = retention.merge(cohort_size, on="cohort_month")
    retention["retention_rate"] = (
        retention["active_customers"] / retention["cohort_size"]
    ).round(4)
    retention["cohort_month"] = retention["cohort_month"].dt.strftime("%Y-%m")

    _persist(conn, "mart_cohort_retention", retention)
    _save_parquet_like_csv(retention, "mart_cohort_retention.csv")
    log.info(f"mart_cohort_retention: {len(retention):,} rows")
    return retention


def mart_payment_summary(conn: sqlite3.Connection) -> pd.DataFrame:
    """Payment method breakdown."""
    sql = """
        SELECT
            p.payment_method,
            oe.order_year,
            COUNT(DISTINCT oe.order_id)   AS total_orders,
            ROUND(SUM(oe.net_revenue), 2) AS total_revenue,
            ROUND(AVG(oe.net_revenue), 2) AS avg_order_value
        FROM stg_payments      p
        JOIN int_orders_enriched oe ON p.order_id = oe.order_id
        WHERE oe.status != 'cancelled'
        GROUP BY p.payment_method, oe.order_year
        ORDER BY oe.order_year, total_revenue DESC
    """
    df = pd.read_sql_query(sql, conn)
    _persist(conn, "mart_payment_summary", df)
    _save_parquet_like_csv(df, "mart_payment_summary.csv")
    log.info(f"mart_payment_summary: {len(df):,} rows")
    return df


def mart_top_products(conn: sqlite3.Connection) -> pd.DataFrame:
    """Top products by revenue, with category and margin."""
    sql = """
        SELECT
            p.product_id,
            p.product_name,
            p.category,
            p.price,
            p.cost,
            p.margin_pct,
            SUM(i.quantity)             AS units_sold,
            ROUND(SUM(i.line_total), 2) AS total_revenue,
            ROUND(SUM(i.line_total) - SUM(p.cost * i.quantity), 2) AS gross_profit
        FROM stg_order_items i
        JOIN stg_products     p  ON i.product_id = p.product_id
        JOIN int_orders_enriched oe ON i.order_id   = oe.order_id
        WHERE oe.status != 'cancelled'
        GROUP BY p.product_id, p.product_name, p.category,
                 p.price, p.cost, p.margin_pct
        ORDER BY total_revenue DESC
    """
    df = pd.read_sql_query(sql, conn)
    df["revenue_rank"] = df["total_revenue"].rank(ascending=False, method="min").astype(int)
    _persist(conn, "mart_top_products", df)
    _save_parquet_like_csv(df, "mart_top_products.csv")
    log.info(f"mart_top_products: {len(df):,} rows")
    return df


# ── Helpers ───────────────────────────────────────────────────────────────────

def _persist(conn: sqlite3.Connection, name: str, df: pd.DataFrame) -> None:
    """Write df to SQLite as a permanent table (replace)."""
    df.to_sql(name, conn, if_exists="replace", index=False)
    conn.commit()


def _save_parquet_like_csv(df: pd.DataFrame, filename: str) -> None:
    """Export mart table to processed/ as CSV (acts like parquet for local use)."""
    path = PROCESSED_DIR / filename
    df.to_csv(path, index=False, encoding="utf-8")


# ── Entry point ───────────────────────────────────────────────────────────────

def run(conn: sqlite3.Connection) -> dict:
    log.info("=" * 60)
    log.info("TRANSFORMATION PIPELINE STARTED")
    log.info("=" * 60)

    # Staging
    stg_customers(conn)
    stg_products(conn)
    stg_orders(conn)
    stg_order_items(conn)
    stg_payments(conn)

    # Intermediate
    int_orders_enriched(conn)
    int_customer_orders(conn)

    # Marts
    results = {
        "fct_orders":           mart_fct_orders(conn),
        "dim_customers":        mart_dim_customers(conn),
        "revenue_daily":        mart_revenue_daily(conn),
        "revenue_by_category":  mart_revenue_by_category(conn),
        "cohort_retention":     mart_cohort_retention(conn),
        "payment_summary":      mart_payment_summary(conn),
        "top_products":         mart_top_products(conn),
    }

    log.info("TRANSFORMATION PIPELINE COMPLETE ✓")
    return results


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))
    from src.ingestion.db_loader import get_connection
    conn = get_connection()
    run(conn)
