"""
Data Generator
==============
Generates realistic synthetic e-commerce data using only Python stdlib +
pandas + numpy + Faker.

Tables produced
---------------
- customers   (2 000 rows)
- products    (300 rows)
- orders      (10 000 rows)
- order_items (20 000–35 000 rows)
- payments    (10 000 rows)

All CSVs are written to data/raw/.
Compatible: Python 3.10, pandas 1.5.x, numpy 1.24.x (32-bit Windows)
"""

import pathlib
import random
import sys
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent))

from config.settings import (
    CATEGORIES, END_DATE, NUM_CUSTOMERS, NUM_ORDERS, NUM_PRODUCTS,
    ORDER_STATUSES, PAYMENT_METHODS, PAYMENT_WEIGHTS, RAW_DIR,
    RANDOM_SEED, START_DATE, STATUS_WEIGHTS,
)
from src.logger import get_logger

log = get_logger("generator")
rng = np.random.default_rng(RANDOM_SEED)
random.seed(RANDOM_SEED)

# ── Use Faker if available, else fall back to built-in lists ──────────────────
try:
    from faker import Faker
    _faker = Faker()
    Faker.seed(RANDOM_SEED)
    _USE_FAKER = True
    log.info("Using Faker for realistic names/addresses.")
except ImportError:
    _USE_FAKER = False
    log.info("Faker not installed — using built-in name lists.")

_FIRST_NAMES = [
    "James","Mary","John","Patricia","Robert","Jennifer","Michael","Linda",
    "William","Barbara","David","Elizabeth","Richard","Susan","Joseph","Jessica",
    "Thomas","Sarah","Charles","Karen","Ahmed","Fatima","Ali","Aisha","Omar",
    "Zainab","Hassan","Nour","Yusuf","Mariam","Liam","Emma","Noah","Olivia",
    "Lucas","Sophia","Mason","Isabella","Ethan","Mia","Aarav","Priya","Ravi",
    "Ananya","Arjun","Kavya","Rohan","Sneha","Vikram","Pooja",
]
_LAST_NAMES = [
    "Smith","Johnson","Williams","Brown","Jones","Garcia","Miller","Davis",
    "Wilson","Taylor","Anderson","Thomas","Jackson","White","Harris","Martin",
    "Khan","Malik","Ahmed","Sheikh","Patel","Sharma","Singh","Gupta","Kumar",
    "Ali","Hassan","Ibrahim","Nasser","Rahman","Thompson","Moore","Lee","Clark",
    "Lewis","Robinson","Walker","Hall","Allen","Young",
]
_CITIES = [
    ("New York","NY","US"),("Los Angeles","CA","US"),("Chicago","IL","US"),
    ("Houston","TX","US"),("Phoenix","AZ","US"),("Dallas","TX","US"),
    ("London","ENG","GB"),("Manchester","ENG","GB"),("Birmingham","ENG","GB"),
    ("Karachi","SND","PK"),("Lahore","PUN","PK"),("Islamabad","ICT","PK"),
    ("Dubai","DXB","AE"),("Abu Dhabi","AZ","AE"),("Sharjah","SHJ","AE"),
    ("Toronto","ON","CA"),("Vancouver","BC","CA"),("Montreal","QC","CA"),
    ("Sydney","NSW","AU"),("Melbourne","VIC","AU"),
]
_DOMAINS   = ["gmail.com","yahoo.com","outlook.com","hotmail.com","icloud.com"]
_ADJS      = ["Premium","Ultra","Smart","Pro","Elite","Compact","Portable","Wireless","Digital","Eco"]
_PROD_NOUNS = {
    "Electronics":    ["Laptop","Headphones","Smartphone","Tablet","Camera","Speaker","Monitor","Keyboard","Mouse","Charger"],
    "Clothing":       ["T-Shirt","Jeans","Jacket","Sneakers","Dress","Hoodie","Suit","Shorts","Scarf","Boots"],
    "Home & Kitchen": ["Blender","Toaster","Knife Set","Coffee Maker","Air Fryer","Pot","Pan","Cutting Board","Mug","Plate Set"],
    "Books":          ["Novel","Cookbook","Textbook","Biography","Self-Help Book","Comic","Dictionary","Atlas","Planner","Notebook"],
    "Sports":         ["Yoga Mat","Dumbbells","Running Shoes","Bicycle","Helmet","Gloves","Water Bottle","Treadmill","Jump Rope","Backpack"],
    "Beauty":         ["Moisturiser","Lipstick","Perfume","Shampoo","Face Mask","Sunscreen","Eyeliner","Foundation","Hair Oil","Serum"],
    "Toys":           ["Lego Set","Board Game","Puzzle","Remote Car","Doll","Action Figure","Teddy Bear","Drone","Yo-Yo","Play-Doh"],
    "Automotive":     ["Car Mat","Seat Cover","Phone Mount","Tire Inflator","Jump Starter","Dash Cam","Oil Filter","Wiper Blade","Air Freshener","Floor Liner"],
    "Grocery":        ["Olive Oil","Protein Bar","Green Tea","Honey","Pasta","Coffee Beans","Oats","Almonds","Chips","Juice"],
    "Furniture":      ["Office Chair","Desk Lamp","Bookshelf","Sofa","Mattress","Wardrobe","Dining Table","Nightstand","Cabinet","Mirror"],
}
_BASE_PRICES = {
    "Electronics":250,"Furniture":200,"Automotive":80,"Clothing":45,
    "Sports":60,"Home & Kitchen":55,"Books":18,"Grocery":12,"Beauty":30,"Toys":35,
}


def _short_id(prefix: str, n: int) -> str:
    return f"{prefix}{n:06d}"


def _random_date(start: str, end: str) -> date:
    s = datetime.strptime(start, "%Y-%m-%d").date()
    e = datetime.strptime(end,   "%Y-%m-%d").date()
    return s + timedelta(days=int(rng.integers(0, (e - s).days + 1)))


def _save_csv(df: pd.DataFrame, path: pathlib.Path) -> None:
    df.to_csv(path, index=False, encoding="utf-8")


# ── Generators ────────────────────────────────────────────────────────────────

def generate_customers(n: int = NUM_CUSTOMERS) -> pd.DataFrame:
    log.info(f"Generating {n:,} customers ...")
    rows = []
    used_emails: set = set()

    for i in range(1, n + 1):
        if _USE_FAKER:
            first = _faker.first_name()
            last  = _faker.last_name()
            city_data = random.choice(_CITIES)
        else:
            first = random.choice(_FIRST_NAMES)
            last  = random.choice(_LAST_NAMES)
            city_data = random.choice(_CITIES)

        city, state, country = city_data
        email = f"{first.lower()}.{last.lower()}{i}@{random.choice(_DOMAINS)}"
        while email in used_emails:
            email = f"{first.lower()}.{last.lower()}{i}_{random.randint(1,99)}@{random.choice(_DOMAINS)}"
        used_emails.add(email)

        rows.append({
            "customer_id":       _short_id("C", i),
            "first_name":        first,
            "last_name":         last,
            "email":             email,
            "city":              city,
            "state":             state,
            "country":           country,
            "registration_date": _random_date(START_DATE, END_DATE).isoformat(),
            "is_active":         random.choices([True, False], weights=[0.88, 0.12])[0],
        })

    df = pd.DataFrame(rows)
    _save_csv(df, RAW_DIR / "customers.csv")
    log.info(f"  -> {len(df):,} customers saved.")
    return df


def generate_products(n: int = NUM_PRODUCTS) -> pd.DataFrame:
    log.info(f"Generating {n:,} products ...")
    rows = []
    per_cat = n // len(CATEGORIES)
    pid = 1

    for cat in CATEGORIES:
        nouns = _PROD_NOUNS.get(cat, ["Item"])
        base  = _BASE_PRICES.get(cat, 50)
        for _ in range(per_cat):
            name  = f"{random.choice(_ADJS)} {random.choice(nouns)}"
            price = round(max(5.0, float(rng.normal(base, base * 0.35))), 2)
            cost  = round(price * float(rng.uniform(0.4, 0.65)), 2)
            rows.append({
                "product_id":   _short_id("P", pid),
                "product_name": name,
                "category":     cat,
                "price":        price,
                "cost":         cost,
                "stock_qty":    int(rng.integers(0, 500)),
                "is_active":    random.choices([True, False], weights=[0.90, 0.10])[0],
            })
            pid += 1

    df = pd.DataFrame(rows)
    _save_csv(df, RAW_DIR / "products.csv")
    log.info(f"  -> {len(df):,} products saved.")
    return df


def generate_orders(customers: pd.DataFrame, n: int = NUM_ORDERS) -> pd.DataFrame:
    log.info(f"Generating {n:,} orders ...")

    # Build lookup dicts once (avoids slow per-row .loc calls)
    cust_ids  = customers["customer_id"].tolist()
    reg_map   = customers.set_index("customer_id")["registration_date"].to_dict()
    city_map  = customers.set_index("customer_id")["city"].to_dict()
    cntry_map = customers.set_index("customer_id")["country"].to_dict()

    rows = []
    for i in range(1, n + 1):
        cid        = random.choice(cust_ids)
        reg        = datetime.strptime(reg_map[cid], "%Y-%m-%d").date()
        order_date = _random_date(reg.isoformat(), END_DATE)
        status     = random.choices(ORDER_STATUSES, weights=STATUS_WEIGHTS)[0]

        delivered_date = None
        if status in ("delivered", "returned"):
            delivered_date = (
                order_date + timedelta(days=int(rng.integers(2, 14)))
            ).isoformat()

        rows.append({
            "order_id":       _short_id("O", i),
            "customer_id":    cid,
            "order_date":     order_date.isoformat(),
            "status":         status,
            "delivered_date": delivered_date,
            "shipping_city":  city_map[cid],
            "country":        cntry_map[cid],
        })

    df = pd.DataFrame(rows)
    _save_csv(df, RAW_DIR / "orders.csv")
    log.info(f"  -> {len(df):,} orders saved.")
    return df


def generate_order_items(orders: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    log.info("Generating order items ...")

    prod_ids  = products["product_id"].tolist()
    price_map = products.set_index("product_id")["price"].to_dict()
    disc_vals = [0, 0.05, 0.10, 0.15, 0.20]
    disc_wts  = [0.50, 0.20, 0.15, 0.10, 0.05]

    rows = []
    item_id = 1
    for oid in orders["order_id"]:
        n_items = int(rng.integers(1, 6))
        chosen  = random.sample(prod_ids, min(n_items, len(prod_ids)))
        for pid in chosen:
            qty        = int(rng.integers(1, 5))
            unit_price = price_map[pid]
            discount   = random.choices(disc_vals, weights=disc_wts)[0]
            line_total = round(unit_price * qty * (1 - discount), 2)
            rows.append({
                "item_id":    _short_id("I", item_id),
                "order_id":   oid,
                "product_id": pid,
                "quantity":   qty,
                "unit_price": unit_price,
                "discount":   discount,
                "line_total": line_total,
            })
            item_id += 1

    df = pd.DataFrame(rows)
    _save_csv(df, RAW_DIR / "order_items.csv")
    log.info(f"  -> {len(df):,} order items saved.")
    return df


def generate_payments(orders: pd.DataFrame) -> pd.DataFrame:
    log.info("Generating payments ...")
    rows = []
    for idx, row in enumerate(orders.itertuples(index=False), 1):
        pay_date = (
            datetime.strptime(row.order_date, "%Y-%m-%d").date()
            + timedelta(days=int(rng.integers(0, 3)))
        ).isoformat()
        rows.append({
            "payment_id":     _short_id("PAY", idx),
            "order_id":       row.order_id,
            "payment_method": random.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS)[0],
            "payment_date":   pay_date,
            "status":         "completed" if row.status != "cancelled" else "refunded",
        })

    df = pd.DataFrame(rows)
    _save_csv(df, RAW_DIR / "payments.csv")
    log.info(f"  -> {len(df):,} payments saved.")
    return df


def run() -> dict:
    log.info("=" * 60)
    log.info("DATA GENERATION STARTED")
    log.info("=" * 60)

    customers   = generate_customers()
    products    = generate_products()
    orders      = generate_orders(customers)
    order_items = generate_order_items(orders, products)
    payments    = generate_payments(orders)

    log.info("DATA GENERATION COMPLETE")
    return {
        "customers":   customers,
        "products":    products,
        "orders":      orders,
        "order_items": order_items,
        "payments":    payments,
    }


if __name__ == "__main__":
    run()
