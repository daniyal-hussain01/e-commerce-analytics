# 🛒 E-Commerce Analytics Pipeline

A complete, production-grade **Data Engineering** project built with Python, SQLite, pandas, and matplotlib. Generates synthetic e-commerce data, runs it through a layered SQL transformation pipeline, performs automated data quality checks, and exports an analytics dashboard.

---

## 📊 Dashboard Preview

| Chart | Description |
|---|---|
| Daily Revenue | Time series with 30-day moving average |
| Monthly Revenue | Bar chart with trend highlights |
| Category Revenue | Horizontal bar by product category |
| Customer Segments | RFM segmentation (Champions → Lost) |
| Cohort Retention | Monthly retention heatmap |
| Payment Methods | Revenue split by payment type |
| Top Products | Top 15 products by revenue |
| Order Status | Pie chart of order status distribution |

---

## 🏗️ Architecture

```
Raw Data (CSV)
     ↓
SQLite Database
     ↓
Staging Layer      → Clean, cast, rename
     ↓
Intermediate Layer → Business logic joins
     ↓
Mart Layer         → Dashboard-ready aggregations
     ↓
Excel Dashboard + Power BI Export + PNG Charts
```

---

## 🚀 Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/<your-username>/ecommerce-analytics.git
cd ecommerce-analytics

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the full pipeline
python main.py
```

**Done in ~60 seconds.** Outputs appear in `data/exports/`.

---

## 📁 Project Structure

```
ecommerce_analytics/
├── main.py                        ← Pipeline entry point
├── requirements.txt               ← Dependencies
│
├── config/
│   └── settings.py                ← All constants (rows, dates, categories)
│
├── src/
│   ├── ingestion/
│   │   ├── data_generator.py      ← Generates 52,000+ synthetic rows
│   │   └── db_loader.py           ← CSV → SQLite with indexes & FK
│   │
│   ├── transformation/
│   │   └── models.py              ← 12 SQL models across 3 layers
│   │
│   ├── quality/
│   │   └── checks.py              ← 39 automated data quality assertions
│   │
│   └── dashboard/
│       └── generator.py           ← Excel + Power BI + 8 PNG charts
│
└── powerbi_guide/
    └── POWER_BI_SETUP.md          ← Step-by-step Power BI instructions
```

---

## 📦 Data Model

```
customers (2,000 rows)
    └── orders (10,000 rows)
            ├── order_items (30,000+ rows)
            └── payments (10,000 rows)

products (300 rows)
    └── order_items
```

---

## 🔄 Pipeline Steps

| Step | Module | Output |
|---|---|---|
| 1. Generate | `data_generator.py` | 5 CSV files |
| 2. Load | `db_loader.py` | SQLite database |
| 3. Transform | `models.py` | 12 tables + 7 CSV marts |
| 4. Quality | `checks.py` | QA report (39 checks) |
| 5. Dashboard | `generator.py` | Excel + Power BI + 8 PNGs |

---

## 📈 Key Metrics Produced

- Total Revenue & GMV
- Average Order Value (AOV)
- Cancellation & Return Rate
- Customer Lifetime Value (LTV)
- RFM Segmentation (Champions / Loyal / At Risk / Lost)
- Monthly Cohort Retention Matrix
- Revenue by Category with Gross Margin %
- Payment Method Revenue Split

---

## 🛠️ Tech Stack

| Tool | Purpose |
|---|---|
| Python 3.10+ | Core language |
| pandas | Data manipulation |
| SQLite | Local data warehouse |
| matplotlib | Chart generation |
| openpyxl | Excel dashboard |
| Faker | Synthetic data generation |

---

## 💻 CLI Options

```bash
python main.py               # Full pipeline
python main.py --skip-gen    # Skip data generation
python main.py --only-dash   # Rebuild dashboard only
```

---

## 📄 License

MIT License — free to use, modify, and distribute.
