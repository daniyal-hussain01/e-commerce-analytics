"""
Project-wide configuration settings.
All paths and constants are centralised here.
"""

import os
import pathlib

# ── Project root ──────────────────────────────────────────────────────────────
ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent

# ── Data directories ──────────────────────────────────────────────────────────
DATA_DIR        = ROOT_DIR / "data"
RAW_DIR         = DATA_DIR / "raw"
PROCESSED_DIR   = DATA_DIR / "processed"
EXPORTS_DIR     = DATA_DIR / "exports"

# ── Database ──────────────────────────────────────────────────────────────────
DB_PATH = DATA_DIR / "ecommerce.db"

# ── Logging ───────────────────────────────────────────────────────────────────
LOGS_DIR  = ROOT_DIR / "logs"
LOG_FILE  = LOGS_DIR / "pipeline.log"

# ── Simulation parameters ─────────────────────────────────────────────────────
NUM_CUSTOMERS   = 2_000
NUM_PRODUCTS    = 300
NUM_ORDERS      = 10_000
START_DATE      = "2022-01-01"
END_DATE        = "2024-12-31"
RANDOM_SEED     = 42

# ── Product categories ────────────────────────────────────────────────────────
CATEGORIES = [
    "Electronics", "Clothing", "Home & Kitchen", "Books",
    "Sports", "Beauty", "Toys", "Automotive", "Grocery", "Furniture",
]

# ── Order statuses ────────────────────────────────────────────────────────────
ORDER_STATUSES = ["delivered", "shipped", "processing", "cancelled", "returned"]
STATUS_WEIGHTS = [0.65, 0.15, 0.08, 0.07, 0.05]

# ── Payment methods ───────────────────────────────────────────────────────────
PAYMENT_METHODS = ["credit_card", "debit_card", "paypal", "bank_transfer", "cash_on_delivery"]
PAYMENT_WEIGHTS = [0.40, 0.25, 0.20, 0.10, 0.05]

# ── Ensure directories exist ──────────────────────────────────────────────────
for _d in (RAW_DIR, PROCESSED_DIR, EXPORTS_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)
