"""
Database Loader
===============
Loads the raw CSV files into a local SQLite database.
Creates all tables with proper types, indexes, and foreign-key constraints.
"""

import pathlib
import sqlite3
import sys

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))

from config.settings import DB_PATH, RAW_DIR
from src.logger import get_logger

log = get_logger("db_loader")


# ── DDL statements ─────────────────────────────────────────────────────────────

_DDL = {
    "customers": """
        CREATE TABLE IF NOT EXISTS customers (
            customer_id       TEXT PRIMARY KEY,
            first_name        TEXT NOT NULL,
            last_name         TEXT NOT NULL,
            email             TEXT UNIQUE NOT NULL,
            city              TEXT,
            state             TEXT,
            country           TEXT,
            registration_date TEXT,
            is_active         INTEGER DEFAULT 1
        );
    """,
    "products": """
        CREATE TABLE IF NOT EXISTS products (
            product_id   TEXT PRIMARY KEY,
            product_name TEXT NOT NULL,
            category     TEXT NOT NULL,
            price        REAL NOT NULL,
            cost         REAL NOT NULL,
            stock_qty    INTEGER DEFAULT 0,
            is_active    INTEGER DEFAULT 1
        );
    """,
    "orders": """
        CREATE TABLE IF NOT EXISTS orders (
            order_id       TEXT PRIMARY KEY,
            customer_id    TEXT NOT NULL,
            order_date     TEXT NOT NULL,
            status         TEXT NOT NULL,
            delivered_date TEXT,
            shipping_city  TEXT,
            country        TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
    """,
    "order_items": """
        CREATE TABLE IF NOT EXISTS order_items (
            item_id    TEXT PRIMARY KEY,
            order_id   TEXT NOT NULL,
            product_id TEXT NOT NULL,
            quantity   INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            discount   REAL DEFAULT 0,
            line_total  REAL NOT NULL,
            FOREIGN KEY (order_id)   REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
    """,
    "payments": """
        CREATE TABLE IF NOT EXISTS payments (
            payment_id     TEXT PRIMARY KEY,
            order_id       TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            payment_date   TEXT NOT NULL,
            status         TEXT NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        );
    """,
}

_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_orders_customer   ON orders(customer_id);",
    "CREATE INDEX IF NOT EXISTS idx_orders_date       ON orders(order_date);",
    "CREATE INDEX IF NOT EXISTS idx_items_order       ON order_items(order_id);",
    "CREATE INDEX IF NOT EXISTS idx_items_product     ON order_items(product_id);",
    "CREATE INDEX IF NOT EXISTS idx_payments_order    ON payments(order_id);",
    "CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);",
]


def get_connection() -> sqlite3.Connection:
    """Return an SQLite connection with FK enforcement enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    log.info("Creating database schema …")
    cur = conn.cursor()
    for table, ddl in _DDL.items():
        cur.execute(ddl)
        log.debug(f"  Table '{table}' ready.")
    for idx in _INDEXES:
        cur.execute(idx)
    conn.commit()
    log.info("Schema created ✓")


def load_table(
    conn: sqlite3.Connection,
    table: str,
    df: pd.DataFrame,
) -> int:
    """Truncate and reload a table. Returns rows inserted."""
    cur = conn.cursor()
    # Temporarily disable FK checks so we can truncate in any order
    cur.execute("PRAGMA foreign_keys = OFF;")
    cur.execute(f"DELETE FROM {table};")
    cur.execute("PRAGMA foreign_keys = ON;")

    # Convert booleans → int for SQLite
    for col in df.select_dtypes(include="bool").columns:
        df[col] = df[col].astype(int)

    df.to_sql(table, conn, if_exists="append", index=False)
    conn.commit()
    count = cur.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
    log.info(f"  Loaded '{table}': {count:,} rows.")
    return count


def run(dataframes: dict) -> sqlite3.Connection:
    """Load all dataframes into the database. Returns open connection."""
    log.info("=" * 60)
    log.info("DATABASE LOADING STARTED")
    log.info(f"  DB path: {DB_PATH}")
    log.info("=" * 60)

    conn = get_connection()
    create_schema(conn)

    load_order = ["customers", "products", "orders", "order_items", "payments"]
    for table in load_order:
        if table in dataframes:
            load_table(conn, table, dataframes[table].copy())
        else:
            # Fallback: read from CSV if df not provided
            csv_path = RAW_DIR / f"{table}.csv"
            if csv_path.exists():
                df = pd.read_csv(csv_path)
                load_table(conn, table, df)
            else:
                log.warning(f"  '{table}' not found — skipping.")

    log.info("DATABASE LOADING COMPLETE ✓")
    return conn


if __name__ == "__main__":
    # Allow running standalone after CSVs have been generated
    run({})
