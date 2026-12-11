# Restaurant Sales Analytics

End-to-end analysis of a year of restaurant orders: cleaning a messy point-of-sale (POS) export in Python, analyzing sales, menu profit and delivery margins, and presenting the results in an interactive dashboard.

**[View the live dashboard](LINK-TO-YOUR-DASHBOARD)** · **[View my portfolio](LINK-TO-YOUR-PORTFOLIO)**

> **Note:** Harbor & Hearth Kitchen is a fictional 80-seat casual restaurant. All data is synthetic. I generated it with realistic seasonality, lunch and dinner peaks, a loyal customer base, and an 18% delivery-app commission.

---

## Business questions

1. When does the restaurant make money, and where is labor being wasted?
2. Which dishes earn their place on the menu?
3. Is the growth in delivery orders actually good for the business?
4. Who are the regular customers, and how much are they worth?

## Dataset

| | |
|---|---|
| Period | January 1 – December 31, 2025 |
| Orders | 39,028 |
| Line items | 112,831 |
| Revenue | $1,575,597 |
| Customers | 5,843 |
| Menu | 19 items in 4 categories |

## Project structure

```
restaurant-sales-analytics/
├── README.md
├── clean_pos_data.py        # cleaning pipeline (raw export -> clean tables)
├── pos_export_raw.csv       # messy POS export, one row per order line (115,104 rows)
├── menu.csv                 # official menu: item, category, price, unit cost
├── orders_clean.csv         # output: one row per order
├── order_items_clean.csv    # output: one row per line item
└── cleaning_log.csv         # output: what each cleaning step changed
```

## Data cleaning

The raw export had the problems you'd expect from a real POS system. `clean_pos_data.py` fixes them in 13 logged steps:

| Problem in the raw export | Fix | Rows / orders affected |
|---|---|---|
| Duplicate rows from the export | Dropped exact duplicates (using `Line No`, so real repeat items in one order are kept) | 1,679 rows |
| Voided orders | Removed orders with status `VOID` | 180 orders |
| Staff test orders | Removed `TEST ITEM` lines and customer ID 0 | 45 orders |
| Three date formats (`2025-03-04`, `03/04/2025`, `Mar 04 2025`) | Parsed each format explicitly into one date type | 33,552 rows |
| 15 spellings of 3 channels (`dine in`, `DoorDash`, `pickup`...) | Mapped to Dine-in, Takeout, Delivery | All rows |
| Misspelled item names (`Clasic Burger`, `Ceasar Salad`, extra spaces) | Matched against the official menu | 3,104 rows |
| Prices stored as text (`$14.50`) | Stripped `$` and converted to numbers | ~15% of rows |
| Decimal-slip prices ($145.00 instead of $14.50) | Replaced with the menu price when exactly 10× too high | 216 rows |
| Missing customer IDs | Kept the sale, flagged as guest | 1,170 orders |
| Ratings outside 1–5 (0, -1, 10) | Set to null | 156 orders |
| Missing order times | Kept the sale, excluded from hourly analysis | 390 orders |

**Validation:** the last step checks that every order's line items add up to its reported subtotal. It finds 0 mismatches.

**Result:** 115,104 raw rows → 112,831 clean line items → 39,028 orders.

## Key findings

### 1. Sales and demand
- **39%** of weekly revenue comes on Friday and Saturday. Monday and Tuesday together bring 20.5%.
- July revenue is **52% higher** than January's.
- The rush windows are **12 pm and 6–7 pm**. The 3 pm hour, Monday to Thursday, averages under 3 orders.

### 2. Menu engineering
Every food item was sorted by popularity (units sold) and profit per plate, split at the menu averages.

| Quadrant | Items | Action |
|---|---|---|
| ⭐ Stars (popular, high margin) | Classic Burger, Pepperoni Pizza, Margherita Pizza | Protect and feature |
| 🐴 Plowhorses (popular, low margin) | Chicken Sandwich, Loaded Fries, Wings | Raise price $0.50–$1.00 or cut portion cost |
| 🧩 Puzzles (high margin, low sales) | Ribeye Steak, Grilled Salmon, Fish Tacos | Promote through servers and menu placement |
| 🐶 Dogs (low on both) | Desserts, Soup, Caesar Salad, Veggie Bowl | Rework or remove |

The three Stars earn **$375K in profit**, 34% of all menu profit.

### 3. Channel profitability
| Channel | Share of orders | Contribution margin* | Avg rating |
|---|---|---|---|
| Dine-in | 49.3% | 69.7% | 4.26 |
| Takeout | 22.0% | 69.7% | 4.24 |
| Delivery | 28.7% | **51.7%** | **3.90** |

*Revenue left after food cost and platform fees.

- Delivery share of orders rose from about **26% to 31%** in the second half of the year.
- The restaurant paid **$81K** in delivery-app commissions.
- Moving 5 points of delivery share to direct takeout would save about **$14K a year**.

### 4. Customer loyalty
- Customers with 13+ visits are **15% of customers but 53% of revenue**.
- **91%** of customers ordered more than once.
- The top 20% of customers by spend bring in **60%** of revenue.

## Recommendations
1. Move staff from Monday/Tuesday afternoons to Friday/Saturday 6–8 pm, and test a 3–5 pm weekday happy hour.
2. Feature high-margin Puzzles (Ribeye, Salmon), reprice the Plowhorses, and consolidate the desserts.
3. Push direct online takeout with a first-order discount to cut delivery commissions.
4. Launch a loyalty program to move 4–6 visit customers into the 7+ tier, and win back regulars who haven't ordered in 30 days.

## Dashboard

The interactive dashboard can be filtered by month range and channel. It includes:
- Summary numbers: revenue, orders, average order, contribution margin, rating and platform fees
- Weekly revenue by channel
- Contribution margin by channel
- Top 10 dishes by profit, revenue or units, with a category filter
- A heatmap of orders by weekday and hour
- The data cleaning log

## How to run

```bash
git clone https://github.com/YOUR-USERNAME/restaurant-sales-analytics.git
cd restaurant-sales-analytics
pip install pandas numpy
python clean_pos_data.py
```

The script reads `pos_export_raw.csv` and `menu.csv` from the same folder. It writes `orders_clean.csv`, `order_items_clean.csv` and `cleaning_log.csv`, and prints a summary of each step.

## Example SQL

Contribution margin by channel, run against the clean tables:

```sql
WITH order_cost AS (
  SELECT order_id, SUM(qty * unit_cost) AS food_cost
  FROM order_items_clean
  GROUP BY order_id
)
SELECT o.channel,
       COUNT(*)                                        AS orders,
       SUM(o.subtotal)                                 AS revenue,
       SUM(o.platform_fee)                             AS fees,
       SUM(o.subtotal - c.food_cost - o.platform_fee)
         / SUM(o.subtotal)                             AS contribution_margin,
       AVG(o.rating)                                   AS avg_rating
FROM orders_clean o
JOIN order_cost c USING (order_id)
GROUP BY o.channel;
```

## Tools
Python (pandas, NumPy) · SQL · HTML/JavaScript (dashboard)

## Contact
**Praveena** ·praveena6141@gmail.com  · [LinkedIn]([https://linkedin.com/in/YOUR-PROFILE](https://www.linkedin.com/in/praveena-m-826261285/))
