# Power BI Dashboard Setup Guide
## E-Commerce Analytics Project

---

## PREREQUISITES

| Requirement | Details |
|---|---|
| Power BI Desktop | Free download: https://powerbi.microsoft.com/desktop |
| File to import | `data/exports/powerbi_export.xlsx` |
| Python version | 3.10 (for running the pipeline) |

---

## STEP 1 — OPEN POWER BI DESKTOP

1. Launch **Power BI Desktop**.
2. On the splash screen, click **"Get Data"** → **Excel Workbook**.
3. Navigate to and select: `data/exports/powerbi_export.xlsx`
4. The Navigator pane will show all 7 sheets. **Check all of them**:
   - FactOrders
   - DimCustomers
   - RevenueDaily
   - RevenueByCategory
   - CohortRetention
   - TopProducts
   - PaymentSummary
5. Click **"Transform Data"** (opens Power Query Editor).

---

## STEP 2 — POWER QUERY TRANSFORMATIONS

### FactOrders sheet
In Power Query Editor:
1. Select `FactOrders` from the left pane.
2. Change column types:
   - `order_date`, `delivered_date`, `payment_date` → **Date**
   - `net_revenue`, `gross_revenue`, `avg_order_value` → **Decimal Number**
   - `total_items`, `total_quantity`, `delivery_days` → **Whole Number**
   - `is_delivered`, `is_cancelled`, `is_returned` → **Whole Number**
3. Click **"Close & Apply"**.

### DimCustomers sheet
1. Change `registration_date`, `first_order_date`, `last_order_date` → **Date**
2. Change `total_spent`, `avg_order_value`, `ltv_estimate` → **Decimal Number**
3. Change `rfm_score`, `r_score`, `f_score`, `m_score` → **Whole Number**

### RevenueDaily sheet
1. Change `order_date` → **Date**
2. Change `total_revenue`, `avg_order_value`, `rev_7d_ma`, `rev_30d_ma` → **Decimal Number**

### All other sheets
- Apply appropriate numeric types to any revenue/count columns.

---

## STEP 3 — DATA MODEL (RELATIONSHIPS)

In the **Model view** (left sidebar icon), create these relationships:

| From Table | From Column | To Table | To Column | Cardinality |
|---|---|---|---|---|
| FactOrders | customer_id | DimCustomers | customer_id | Many-to-One |
| FactOrders | order_ym | RevenueDaily | order_ym | Many-to-One |
| FactOrders | order_ym | RevenueByCategory | order_ym | Many-to-Many |

**How to create a relationship:**
1. Go to **Model view**.
2. Drag `customer_id` from `FactOrders` onto `customer_id` in `DimCustomers`.
3. In the dialog, set Cardinality to **Many to one (*:1)**.
4. Set Cross filter direction to **Single**.
5. Click OK.

---

## STEP 4 — DAX MEASURES

In the **Report view**, right-click `FactOrders` → **New measure** and add:

```dax
-- Total Revenue
Total Revenue = SUM(FactOrders[net_revenue])

-- Total Orders
Total Orders = COUNTROWS(FactOrders)

-- Average Order Value
AOV = DIVIDE([Total Revenue], [Total Orders], 0)

-- Cancellation Rate
Cancellation Rate % =
    DIVIDE(
        CALCULATE(COUNTROWS(FactOrders), FactOrders[status] = "cancelled"),
        [Total Orders],
        0
    ) * 100

-- Return Rate
Return Rate % =
    DIVIDE(
        CALCULATE(COUNTROWS(FactOrders), FactOrders[status] = "returned"),
        [Total Orders],
        0
    ) * 100

-- Revenue MoM Growth %
Revenue MoM % =
VAR CurrentMonth = [Total Revenue]
VAR PrevMonth =
    CALCULATE(
        [Total Revenue],
        DATEADD(FactOrders[order_date], -1, MONTH)
    )
RETURN
    DIVIDE(CurrentMonth - PrevMonth, PrevMonth, 0) * 100

-- Delivered Revenue (exclude cancelled/returned)
Delivered Revenue =
    CALCULATE(
        SUM(FactOrders[net_revenue]),
        FactOrders[status] = "delivered"
    )

-- Champion Customer Count
Champion Customers =
    CALCULATE(
        COUNTROWS(DimCustomers),
        DimCustomers[customer_segment] = "Champions"
    )

-- Avg LTV
Avg LTV = AVERAGE(DimCustomers[ltv_estimate])

-- Churn Rate
Churn Rate % =
    DIVIDE(
        CALCULATE(COUNTROWS(DimCustomers), DimCustomers[is_churned] = 1),
        COUNTROWS(DimCustomers),
        0
    ) * 100
```

---

## STEP 5 — BUILD THE REPORT PAGES

### PAGE 1: Executive Overview

**Add these visuals:**

1. **KPI Cards** (top row — use Card visual):
   - Total Revenue
   - Total Orders
   - AOV
   - Cancellation Rate %
   - Champion Customers

2. **Line Chart** — Revenue Trend:
   - X-axis: `order_date` (from FactOrders, set to Month)
   - Y-axis: `Total Revenue`
   - Secondary Y: `AOV`
   - Title: "Monthly Revenue & AOV Trend"

3. **Clustered Bar Chart** — Revenue by Status:
   - X-axis: `status`
   - Y-axis: `Total Revenue`
   - Title: "Revenue by Order Status"

4. **Donut Chart** — Payment Methods:
   - Legend: `payment_method` (from FactOrders)
   - Values: `Total Revenue`

5. **Slicer** — Year filter:
   - Field: `order_year` (from FactOrders)
   - Style: Dropdown

---

### PAGE 2: Revenue Analysis

1. **Area Chart** — Daily Revenue with MA:
   - X-axis: `order_date`
   - Y-axis: `total_revenue` (from RevenueDaily)
   - Secondary line: `rev_30d_ma`

2. **Matrix** — Revenue by Category & Month:
   - Rows: `category`
   - Columns: `order_ym`
   - Values: `net_revenue`
   - Enable conditional formatting (Data bars)

3. **Treemap** — Category Share:
   - Group: `category`
   - Values: `net_revenue`

4. **Bar Chart** — Top 15 Products:
   - Y-axis: `product_name` (from TopProducts)
   - X-axis: `total_revenue`
   - Sort: Descending
   - Color by: `category`

---

### PAGE 3: Customer Analytics

1. **KPI Cards**:
   - Total Customers
   - Avg LTV
   - Churn Rate %
   - Champion Customers

2. **Bar Chart** — Customer Segments:
   - X-axis: `customer_segment`
   - Y-axis: Count of customers
   - Custom colors: Champions=Green, Loyal=Blue, At Risk=Orange, Lost=Red

3. **Scatter Chart** — LTV vs Total Orders:
   - X-axis: `total_orders`
   - Y-axis: `ltv_estimate`
   - Size: `total_spent`
   - Color: `customer_segment`
   - Details: `full_name`

4. **Map Visual** — Customers by Country:
   - Location: `country`
   - Size/Color: Count of customers or `total_spent`

5. **Table** — Top 20 Customers:
   - Columns: full_name, country, total_orders, total_spent, customer_segment, ltv_estimate
   - Sort by total_spent descending

---

### PAGE 4: Cohort Retention

1. **Matrix** — Cohort Heatmap:
   - Rows: `cohort_month`
   - Columns: `period_number`
   - Values: `retention_rate`
   - Enable **Conditional Formatting → Background Color**
     - Min = white (0%), Max = dark blue (100%)
   - Title: "Monthly Cohort Retention"

2. **Line Chart** — Retention by Period:
   - X-axis: `period_number`
   - Y-axis: `retention_rate`
   - Legend: `cohort_month` (select recent 6 months)

3. **Card** — Average Month-1 Retention:
   ```dax
   M1 Retention =
   CALCULATE(
       AVERAGE(CohortRetention[retention_rate]),
       CohortRetention[period_number] = 1
   )
   ```

---

## STEP 6 — FORMATTING & THEME

### Apply a Theme
1. Go to **View** → **Themes** → **Browse for themes**.
2. Or use built-in: **View** → **Themes** → **Executive**.

### Recommended colour palette
- Primary Blue:  `#2563EB`
- Success Green: `#16A34A`
- Warning Amber: `#D97706`
- Danger Red:    `#DC2626`
- Purple:        `#7C3AED`

### Page background
1. Click canvas (not a visual).
2. **Format pane** → **Canvas background** → Color: `#F8FAFC`, Transparency: 0%.

### Visual borders
For each visual: **Format pane** → **Visual border** → On, Color: `#BFDBFE`, Rounded corners.

---

## STEP 7 — SLICERS (CROSS-FILTERING)

Add these slicers on each page:

| Slicer | Field | Style |
|---|---|---|
| Year | FactOrders[order_year] | Dropdown |
| Country | FactOrders[country] | List |
| Category | RevenueByCategory[category] | Dropdown |
| Customer Segment | DimCustomers[customer_segment] | List |
| Order Status | FactOrders[status] | List |

Enable **"Sync Slicers"** (View → Sync Slicers) so filters work across all pages.

---

## STEP 8 — PUBLISH & SHARE

1. Click **File → Save As** → `ECommerce_Analytics.pbix`
2. To share: **Home → Publish** (requires Power BI Pro or free workspace).
3. For local sharing: **File → Export → Export to PDF**.

---

## TROUBLESHOOTING

| Problem | Fix |
|---|---|
| Blank visuals | Check column types (Date vs Text) in Power Query |
| Relationship errors | Ensure no duplicate keys in dimension tables |
| DAX errors | Confirm table/column names match exactly (case-sensitive) |
| Slow refresh | Add filters in Power Query to reduce row count |
| Map not showing | Enable Bing Maps in File → Options → Security |

---

*Generated by E-Commerce Analytics Pipeline*
*Data source: data/exports/powerbi_export.xlsx*
