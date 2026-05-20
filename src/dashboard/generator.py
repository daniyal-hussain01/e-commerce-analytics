"""
Analytics Dashboard Generator
==============================
Produces:
  1. A multi-sheet Excel workbook  →  data/exports/analytics_dashboard.xlsx
  2. Individual PNG chart files    →  data/exports/charts/
  3. A summary CSV for Power BI    →  data/exports/powerbi_export.xlsx

Uses only pandas + matplotlib + openpyxl (no plotly/dash required).
"""

import pathlib
import sqlite3
import sys
import warnings
from io import BytesIO

import matplotlib
matplotlib.use("Agg")   # non-interactive backend — safe on all systems
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.chart.series import SeriesLabel
from openpyxl.styles import (
    Alignment, Border, Font, GradientFill, PatternFill, Side,
)
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))

from config.settings import EXPORTS_DIR
from src.logger import get_logger

warnings.filterwarnings("ignore")
log = get_logger("dashboard")

CHARTS_DIR = EXPORTS_DIR / "charts"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

# ── Colour palette ────────────────────────────────────────────────────────────
_PALETTE = ["#2563EB","#16A34A","#DC2626","#D97706","#7C3AED",
            "#0891B2","#DB2777","#65A30D","#EA580C","#475569"]
_BLUE   = "#2563EB"
_GREEN  = "#16A34A"
_RED    = "#DC2626"
_ORANGE = "#D97706"
_PURPLE = "#7C3AED"

_HEADER_FILL   = PatternFill("solid", fgColor="2563EB")
_ALT_FILL      = PatternFill("solid", fgColor="EFF6FF")
_HEADER_FONT   = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
_BODY_FONT     = Font(name="Calibri", size=10)
_TITLE_FONT    = Font(name="Calibri", bold=True, size=14, color="1E3A5F")
_THIN          = Side(style="thin", color="BFDBFE")
_BORDER        = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_CENTER        = Alignment(horizontal="center", vertical="center", wrap_text=True)
_LEFT          = Alignment(horizontal="left",   vertical="center")


# ════════════════════════════════════════════════════════════════════════════
# DATA LOADING
# ════════════════════════════════════════════════════════════════════════════

def _load(conn: sqlite3.Connection, table: str) -> pd.DataFrame:
    try:
        return pd.read_sql_query(f"SELECT * FROM {table}", conn)
    except Exception as exc:
        log.warning(f"Could not load {table}: {exc}")
        return pd.DataFrame()


# ════════════════════════════════════════════════════════════════════════════
# MATPLOTLIB CHARTS  →  PNG files
# ════════════════════════════════════════════════════════════════════════════

def _style_ax(ax: plt.Axes, title: str = "") -> None:
    ax.set_facecolor("#F8FAFC")
    ax.figure.patch.set_facecolor("white")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(colors="#475569", labelsize=9)
    ax.yaxis.grid(True, color="#E2E8F0", linewidth=0.6, zorder=0)
    if title:
        ax.set_title(title, fontsize=12, fontweight="bold",
                     color="#1E3A5F", pad=10)


def chart_daily_revenue(df: pd.DataFrame) -> pathlib.Path:
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(pd.to_datetime(df["order_date"]), df["total_revenue"],
            color=_BLUE, linewidth=1.2, alpha=0.6, label="Daily revenue")
    ax.plot(pd.to_datetime(df["order_date"]), df["rev_30d_ma"],
            color=_ORANGE, linewidth=2.2, label="30-day MA")
    ax.fill_between(pd.to_datetime(df["order_date"]),
                    df["total_revenue"], alpha=0.10, color=_BLUE)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f"${x:,.0f}"))
    _style_ax(ax, "Daily Revenue with 30-Day Moving Average")
    ax.legend(fontsize=9, framealpha=0.8)
    ax.set_xlabel("Date", fontsize=9, color="#475569")
    fig.tight_layout()
    path = CHARTS_DIR / "daily_revenue.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    log.debug(f"  Chart saved: {path.name}")
    return path


def chart_monthly_revenue(df: pd.DataFrame) -> pathlib.Path:
    if df.empty:
        return None
    monthly = (
        df.groupby("order_ym")["total_revenue"]
          .sum()
          .reset_index()
          .sort_values("order_ym")
    )
    fig, ax = plt.subplots(figsize=(12, 4))
    bars = ax.bar(monthly["order_ym"], monthly["total_revenue"],
                  color=_BLUE, width=0.6, zorder=3, edgecolor="white")
    # highlight last 3 bars in orange
    for b in bars[-3:]:
        b.set_color(_ORANGE)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f"${x:,.0f}"))
    ax.set_xticklabels(monthly["order_ym"], rotation=45, ha="right", fontsize=8)
    _style_ax(ax, "Monthly Revenue")
    fig.tight_layout()
    path = CHARTS_DIR / "monthly_revenue.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_category_revenue(df: pd.DataFrame) -> pathlib.Path:
    if df.empty:
        return None
    cat = (
        df.groupby("category")["net_revenue"]
          .sum()
          .sort_values(ascending=True)
          .tail(10)
    )
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(cat.index, cat.values,
                   color=_PALETTE[:len(cat)], edgecolor="white", height=0.6)
    for bar, val in zip(bars, cat.values):
        ax.text(val + cat.values.max() * 0.01, bar.get_y() + bar.get_height() / 2,
                f"${val:,.0f}", va="center", fontsize=8, color="#1E3A5F")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f"${x:,.0f}"))
    _style_ax(ax, "Revenue by Category")
    fig.tight_layout()
    path = CHARTS_DIR / "category_revenue.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_order_status(df: pd.DataFrame) -> pathlib.Path:
    if df.empty:
        return None
    status_cnt = df["status"].value_counts()
    colors = {
        "delivered": _GREEN, "shipped": _BLUE,
        "processing": _ORANGE, "cancelled": _RED, "returned": _PURPLE,
    }
    c = [colors.get(s, "#94A3B8") for s in status_cnt.index]
    fig, ax = plt.subplots(figsize=(6, 6))
    wedges, texts, autotexts = ax.pie(
        status_cnt.values, labels=status_cnt.index,
        colors=c, autopct="%1.1f%%", startangle=90,
        wedgeprops={"edgecolor": "white", "linewidth": 1.5},
        pctdistance=0.82,
    )
    for at in autotexts:
        at.set_fontsize(8)
        at.set_color("white")
        at.set_fontweight("bold")
    ax.set_title("Order Status Distribution", fontsize=12,
                 fontweight="bold", color="#1E3A5F")
    fig.tight_layout()
    path = CHARTS_DIR / "order_status.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_customer_segments(df: pd.DataFrame) -> pathlib.Path:
    if df.empty or "customer_segment" not in df.columns:
        return None
    seg = df["customer_segment"].value_counts()
    order = ["Champions","Loyal","Potential Loyal","At Risk","Lost"]
    seg   = seg.reindex([s for s in order if s in seg.index])
    seg_colors = {
        "Champions": _GREEN, "Loyal": _BLUE,
        "Potential Loyal": _ORANGE, "At Risk": _RED, "Lost": "#94A3B8",
    }
    c = [seg_colors.get(s, _BLUE) for s in seg.index]
    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.bar(seg.index, seg.values, color=c,
                  edgecolor="white", width=0.55, zorder=3)
    for bar, val in zip(bars, seg.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 5,
                f"{val:,}", ha="center", va="bottom", fontsize=9,
                fontweight="bold", color="#1E3A5F")
    _style_ax(ax, "Customer Segments (RFM)")
    ax.set_ylabel("Customers", fontsize=9, color="#475569")
    fig.tight_layout()
    path = CHARTS_DIR / "customer_segments.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_cohort_retention(df: pd.DataFrame) -> pathlib.Path:
    if df.empty:
        return None
    pivot = df.pivot_table(
        index="cohort_month", columns="period_number",
        values="retention_rate", aggfunc="mean",
    )
    pivot = pivot[[c for c in pivot.columns if 0 <= c <= 11]]
    if pivot.empty:
        return None

    fig, ax = plt.subplots(figsize=(14, max(4, len(pivot) * 0.5)))
    im = ax.imshow(pivot.values, cmap="Blues", aspect="auto",
                   vmin=0, vmax=1)

    ax.set_xticks(range(len(pivot.columns)))
    ax.set_xticklabels([f"M+{c}" for c in pivot.columns], fontsize=8)
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(pivot.index, fontsize=8)

    for i in range(len(pivot.index)):
        for j in range(len(pivot.columns)):
            val = pivot.values[i, j]
            if not np.isnan(val):
                ax.text(j, i, f"{val:.0%}", ha="center", va="center",
                        fontsize=7,
                        color="white" if val > 0.5 else "#1E3A5F")

    plt.colorbar(im, ax=ax, fraction=0.03, label="Retention Rate")
    ax.set_title("Monthly Cohort Retention Heatmap",
                 fontsize=12, fontweight="bold", color="#1E3A5F", pad=10)
    ax.set_xlabel("Months Since First Purchase", fontsize=9)
    ax.set_ylabel("Cohort (First Purchase Month)", fontsize=9)
    fig.tight_layout()
    path = CHARTS_DIR / "cohort_retention.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_payment_methods(df: pd.DataFrame) -> pathlib.Path:
    if df.empty:
        return None
    pm = (
        df.groupby("payment_method")["total_revenue"]
          .sum()
          .sort_values(ascending=False)
    )
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))

    # Pie
    axes[0].pie(pm.values, labels=pm.index,
                colors=_PALETTE[:len(pm)],
                autopct="%1.1f%%", startangle=90,
                wedgeprops={"edgecolor": "white", "linewidth": 1.5})
    axes[0].set_title("Revenue Share by Payment Method",
                      fontsize=10, fontweight="bold", color="#1E3A5F")

    # Bar
    axes[1].bar(pm.index, pm.values, color=_PALETTE[:len(pm)],
                edgecolor="white", zorder=3)
    axes[1].yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
    axes[1].set_xticklabels(pm.index, rotation=25, ha="right", fontsize=8)
    _style_ax(axes[1], "Revenue by Payment Method")

    fig.tight_layout()
    path = CHARTS_DIR / "payment_methods.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_top_products(df: pd.DataFrame) -> pathlib.Path:
    if df.empty:
        return None
    top = df.head(15).sort_values("total_revenue", ascending=True)
    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.barh(top["product_name"], top["total_revenue"],
                   color=_BLUE, edgecolor="white", height=0.6, zorder=3)
    for bar, val in zip(bars, top["total_revenue"]):
        ax.text(val + top["total_revenue"].max() * 0.01,
                bar.get_y() + bar.get_height() / 2,
                f"${val:,.0f}", va="center", fontsize=7, color="#1E3A5F")
    ax.xaxis.set_major_formatter(
        mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
    _style_ax(ax, "Top 15 Products by Revenue")
    fig.tight_layout()
    path = CHARTS_DIR / "top_products.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


# ════════════════════════════════════════════════════════════════════════════
# EXCEL WORKBOOK
# ════════════════════════════════════════════════════════════════════════════

def _write_df_to_sheet(ws, df: pd.DataFrame, start_row: int = 1) -> None:
    """Write a DataFrame into an openpyxl worksheet with styled headers."""
    for c_idx, col_name in enumerate(df.columns, 1):
        cell = ws.cell(row=start_row, column=c_idx, value=col_name)
        cell.font        = _HEADER_FONT
        cell.fill        = _HEADER_FILL
        cell.alignment   = _CENTER
        cell.border      = _BORDER

    for r_idx, row in enumerate(
        dataframe_to_rows(df, index=False, header=False), start_row + 1
    ):
        for c_idx, value in enumerate(row, 1):
            cell           = ws.cell(row=r_idx, column=c_idx, value=value)
            cell.font      = _BODY_FONT
            cell.alignment = _LEFT
            cell.border    = _BORDER
            if r_idx % 2 == 0:
                cell.fill = _ALT_FILL


def _set_col_widths(ws, df: pd.DataFrame, start_row: int = 1) -> None:
    for c_idx, col_name in enumerate(df.columns, 1):
        max_len = max(
            len(str(col_name)),
            df.iloc[:, c_idx - 1].astype(str).str.len().max() if len(df) else 0,
        )
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max_len + 4, 40)


def _add_title(ws, title: str, ncols: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    cell           = ws.cell(1, 1, value=title)
    cell.font      = _TITLE_FONT
    cell.alignment = Alignment(horizontal="center", vertical="center")
    cell.fill      = PatternFill("solid", fgColor="EFF6FF")
    ws.row_dimensions[1].height = 30


def build_excel_dashboard(
    conn: sqlite3.Connection,
    dfs: dict,
) -> pathlib.Path:
    log.info("Building Excel dashboard …")
    wb = Workbook()
    wb.remove(wb.active)   # remove default sheet

    # ── Sheet 1: KPI Summary ─────────────────────────────────────────────────
    ws_kpi = wb.create_sheet("📊 KPI Summary")
    fct   = dfs.get("fct_orders", pd.DataFrame())
    dim_c = dfs.get("dim_customers", pd.DataFrame())

    kpis = []
    if not fct.empty:
        delivered = fct[fct["status"] == "delivered"]
        total_rev  = fct["net_revenue"].sum()
        total_ord  = len(fct)
        aov        = fct["net_revenue"].mean()
        canc_rate  = fct["is_cancelled"].mean() * 100
        ret_rate   = fct["is_returned"].mean()  * 100
        avg_del    = fct["delivery_days"].dropna().mean()

        kpis += [
            ("Total Revenue",        f"${total_rev:,.2f}",   "Sum of all net order revenue"),
            ("Total Orders",          f"{total_ord:,}",        "All orders regardless of status"),
            ("Delivered Orders",      f"{len(delivered):,}",   "Orders with status = delivered"),
            ("Avg Order Value (AOV)", f"${aov:,.2f}",          "Mean net revenue per order"),
            ("Cancellation Rate",     f"{canc_rate:.2f}%",     "% of orders cancelled"),
            ("Return Rate",           f"{ret_rate:.2f}%",      "% of orders returned"),
            ("Avg Delivery Time",     f"{avg_del:.1f} days",   "Mean days from order to delivery"),
        ]

    if not dim_c.empty:
        kpis += [
            ("Total Customers",   f"{len(dim_c):,}",                           "Unique customers"),
            ("Champion Customers",f"{(dim_c['customer_segment']=='Champions').sum():,}", "RFM top segment"),
            ("Churned Customers", f"{dim_c['is_churned'].sum():,}",              "No order in 90 days"),
            ("Avg LTV Estimate",  f"${dim_c['ltv_estimate'].mean():,.2f}",       "Estimated lifetime value"),
        ]

    _add_title(ws_kpi, "E-Commerce Analytics KPI Summary", 3)
    headers = ["KPI", "Value", "Description"]
    for c_idx, h in enumerate(headers, 1):
        cell = ws_kpi.cell(3, c_idx, value=h)
        cell.font = _HEADER_FONT; cell.fill = _HEADER_FILL
        cell.alignment = _CENTER; cell.border = _BORDER

    for r_idx, (kpi, val, desc) in enumerate(kpis, 4):
        for c_idx, v in enumerate([kpi, val, desc], 1):
            cell = ws_kpi.cell(r_idx, c_idx, value=v)
            cell.font = _BODY_FONT; cell.alignment = _LEFT
            cell.border = _BORDER
            if r_idx % 2 == 0:
                cell.fill = _ALT_FILL

    ws_kpi.column_dimensions["A"].width = 28
    ws_kpi.column_dimensions["B"].width = 20
    ws_kpi.column_dimensions["C"].width = 45

    # ── Sheet 2: Daily Revenue ────────────────────────────────────────────────
    rev_d = dfs.get("revenue_daily", pd.DataFrame())
    if not rev_d.empty:
        ws_rev = wb.create_sheet("📈 Daily Revenue")
        _add_title(ws_rev, "Daily Revenue Analysis", len(rev_d.columns))
        _write_df_to_sheet(ws_rev, rev_d, start_row=3)
        _set_col_widths(ws_rev, rev_d, start_row=3)

    # ── Sheet 3: Category Revenue ─────────────────────────────────────────────
    cat_rev = dfs.get("revenue_by_category", pd.DataFrame())
    if not cat_rev.empty:
        ws_cat = wb.create_sheet("🏷️ By Category")
        _add_title(ws_cat, "Revenue & Margin by Category", len(cat_rev.columns))
        _write_df_to_sheet(ws_cat, cat_rev, start_row=3)
        _set_col_widths(ws_cat, cat_rev, start_row=3)

    # ── Sheet 4: Customer Dim ─────────────────────────────────────────────────
    if not dim_c.empty:
        ws_cust = wb.create_sheet("👥 Customers")
        _add_title(ws_cust, "Customer Dimension (RFM & LTV)", len(dim_c.columns))
        _write_df_to_sheet(ws_cust, dim_c, start_row=3)
        _set_col_widths(ws_cust, dim_c, start_row=3)

    # ── Sheet 5: Cohort Retention ─────────────────────────────────────────────
    cohort = dfs.get("cohort_retention", pd.DataFrame())
    if not cohort.empty:
        ws_coh = wb.create_sheet("🔄 Cohorts")
        _add_title(ws_coh, "Cohort Retention Analysis", len(cohort.columns))
        _write_df_to_sheet(ws_coh, cohort, start_row=3)
        _set_col_widths(ws_coh, cohort, start_row=3)

    # ── Sheet 6: Top Products ─────────────────────────────────────────────────
    top_p = dfs.get("top_products", pd.DataFrame())
    if not top_p.empty:
        ws_prod = wb.create_sheet("🛒 Top Products")
        _add_title(ws_prod, "Top Products by Revenue", len(top_p.columns))
        _write_df_to_sheet(ws_prod, top_p, start_row=3)
        _set_col_widths(ws_prod, top_p, start_row=3)

    # ── Sheet 7: Payment Summary ──────────────────────────────────────────────
    pay_s = dfs.get("payment_summary", pd.DataFrame())
    if not pay_s.empty:
        ws_pay = wb.create_sheet("💳 Payments")
        _add_title(ws_pay, "Payment Method Summary", len(pay_s.columns))
        _write_df_to_sheet(ws_pay, pay_s, start_row=3)
        _set_col_widths(ws_pay, pay_s, start_row=3)

    # ── Sheet 8: Fact Orders ──────────────────────────────────────────────────
    if not fct.empty:
        ws_fct = wb.create_sheet("📦 Fact Orders")
        _add_title(ws_fct, "Fact Orders (Full Detail)", len(fct.columns))
        _write_df_to_sheet(ws_fct, fct, start_row=3)
        _set_col_widths(ws_fct, fct, start_row=3)

    out = EXPORTS_DIR / "analytics_dashboard.xlsx"
    wb.save(out)
    log.info(f"Excel dashboard saved: {out}")
    return out


# ════════════════════════════════════════════════════════════════════════════
# POWER BI EXPORT  →  one Excel file per mart table
# ════════════════════════════════════════════════════════════════════════════

def build_powerbi_export(dfs: dict) -> pathlib.Path:
    log.info("Building Power BI export workbook …")
    out = EXPORTS_DIR / "powerbi_export.xlsx"

    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        sheet_map = {
            "FactOrders":        "fct_orders",
            "DimCustomers":      "dim_customers",
            "RevenueDaily":      "revenue_daily",
            "RevenueByCategory": "revenue_by_category",
            "CohortRetention":   "cohort_retention",
            "TopProducts":       "top_products",
            "PaymentSummary":    "payment_summary",
        }
        for sheet_name, key in sheet_map.items():
            df = dfs.get(key, pd.DataFrame())
            if not df.empty:
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                log.debug(f"  Power BI sheet '{sheet_name}': {len(df):,} rows")

    log.info(f"Power BI export saved: {out}")
    return out


# ════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════

def run(conn: sqlite3.Connection, dfs: dict) -> None:
    log.info("=" * 60)
    log.info("DASHBOARD GENERATION STARTED")
    log.info("=" * 60)

    # ── Generate PNG charts ───────────────────────────────────────────────────
    log.info("Rendering charts …")
    chart_daily_revenue(dfs.get("revenue_daily",       pd.DataFrame()))
    chart_monthly_revenue(dfs.get("revenue_daily",     pd.DataFrame()))
    chart_category_revenue(dfs.get("revenue_by_category", pd.DataFrame()))
    chart_order_status(dfs.get("fct_orders",           pd.DataFrame()))
    chart_customer_segments(dfs.get("dim_customers",   pd.DataFrame()))
    chart_cohort_retention(dfs.get("cohort_retention", pd.DataFrame()))
    chart_payment_methods(dfs.get("payment_summary",   pd.DataFrame()))
    chart_top_products(dfs.get("top_products",         pd.DataFrame()))

    # ── Build Excel & Power BI exports ────────────────────────────────────────
    build_excel_dashboard(conn, dfs)
    build_powerbi_export(dfs)

    log.info("DASHBOARD GENERATION COMPLETE ✓")
    log.info(f"  Charts dir : {CHARTS_DIR}")
    log.info(f"  Excel file : {EXPORTS_DIR / 'analytics_dashboard.xlsx'}")
    log.info(f"  PowerBI    : {EXPORTS_DIR / 'powerbi_export.xlsx'}")


if __name__ == "__main__":
    from src.ingestion.db_loader import get_connection
    conn = get_connection()
    run(conn, {})
