"""
Clean the Harbor & Hearth Kitchen point-of-sale export.

Input : pos_export_raw.csv  (one row per order line, straight from the POS)
        menu.csv            (official menu: item, category, price, unit_cost)
Output: orders_clean.csv, order_items_clean.csv, cleaning_log.csv

Run:   python clean_pos_data.py
"""
import pandas as pd
import numpy as np

log = []


def step(name, before, after, note=""):
    log.append({"step": name, "rows_before": before, "rows_after": after,
                "rows_changed": before - after if before != after else None, "note": note})
    print(f"{name:<38} {before:>8,} -> {after:>8,}  {note}")


raw = pd.read_csv("pos_export_raw.csv", dtype=str)
menu = pd.read_csv("menu.csv")
df = raw.copy()

# 1. Consistent snake_case column names
df.columns = (df.columns.str.strip().str.lower().str.replace(" ", "_"))
step("1. Rename columns to snake_case", len(df), len(df))

# 2. Exact duplicate rows (export glitch). Line No makes legit repeat items unique.
n = len(df)
df = df.drop_duplicates()
step("2. Drop duplicate export rows", n, len(df), f"{n - len(df):,} duplicate rows removed")

# 3. Voided orders never happened
n = len(df)
voided = df.loc[df.status.str.upper() == "VOID", "order_id"].nunique()
df = df[df.status.str.upper() != "VOID"]
step("3. Remove voided orders", n, len(df), f"{voided} voided orders")

# 4. Staff test orders
n = len(df)
is_test = df.item_name.str.upper().str.contains("TEST") | (pd.to_numeric(df.customer_id, errors="coerce") == 0)
test_orders = df.loc[is_test, "order_id"].nunique()
df = df[~df.order_id.isin(df.loc[is_test, "order_id"])]
step("4. Remove test orders", n, len(df), f"{test_orders} test orders")

# 5. Dates arrive in three formats: 2025-03-04, 03/04/2025, Mar 04 2025
fmt_counts = {"ISO": df.order_date.str.match(r"^\d{4}-\d{2}-\d{2}$").sum(),
              "US": df.order_date.str.match(r"^\d{2}/\d{2}/\d{4}$").sum(),
              "Text": df.order_date.str.match(r"^[A-Za-z]{3} ").sum()}
parsed = pd.to_datetime(df.order_date, format="%Y-%m-%d", errors="coerce")
parsed = parsed.fillna(pd.to_datetime(df.order_date, format="%m/%d/%Y", errors="coerce"))
parsed = parsed.fillna(pd.to_datetime(df.order_date, format="%b %d %Y", errors="coerce"))
assert parsed.notna().all(), "Unparsed dates remain"
df["order_date"] = parsed
step("5. Standardize mixed date formats", len(df), len(df),
     f"{fmt_counts['US']:,} US-format and {fmt_counts['Text']:,} text-format rows converted")

# 6. Channel: 15 spellings -> 3 channels
channel_map = {"dinein": "Dine-in", "dine-in": "Dine-in", "dine in": "Dine-in",
               "takeout": "Takeout", "take out": "Takeout", "take-out": "Takeout", "pickup": "Takeout",
               "delivery": "Delivery", "uber eats": "Delivery", "doordash": "Delivery"}
before_vals = df.channel.nunique()
df["channel"] = df.channel.str.strip().str.lower().map(channel_map)
assert df.channel.notna().all(), "Unmapped channel value"
step("6. Standardize channel names", len(df), len(df), f"{before_vals} spellings -> 3 channels")

# 7. Item names: whitespace, casing and typos -> official menu names
typos = {"clasic burger": "Classic Burger", "margarita pizza": "Margherita Pizza",
         "ceasar salad": "Caesar Salad", "wings 10pc": "Wings (10pc)"}
official = {name.lower(): name for name in menu.item}
key = df.item_name.str.strip().str.lower()
fixed = key.map(typos).fillna(key.map(official))
changed = (fixed != df.item_name).sum()
assert fixed.notna().all(), f"Unknown items: {df.item_name[fixed.isna()].unique()}"
df["item_name"] = fixed
step("7. Fix item names against the menu", len(df), len(df), f"{changed:,} names corrected")

# 8. Prices: strip '$', then fix decimal slips (14.50 keyed as 145.00) using the menu price
df["unit_price"] = pd.to_numeric(df.unit_price.str.replace("$", "", regex=False))
df = df.merge(menu[["item", "price"]].rename(columns={"item": "item_name", "price": "menu_price"}),
              on="item_name", how="left")
slips = np.isclose(df.unit_price, df.menu_price * 10)
df.loc[slips, "unit_price"] = df.loc[slips, "menu_price"]
off_menu = (~np.isclose(df.unit_price, df.menu_price)).sum()
df = df.drop(columns="menu_price")
step("8. Parse prices and fix decimal slips", len(df), len(df),
     f"{slips.sum()} decimal-slip prices fixed; {off_menu} prices still off-menu")

# 9. Numeric types
for c in ["qty", "order_id", "line_no"]:
    df[c] = pd.to_numeric(df[c]).astype(int)
for c in ["unit_cost", "order_subtotal", "delivery_platform_fee"]:
    df[c] = pd.to_numeric(df[c])
step("9. Convert numeric columns", len(df), len(df))

# 10. Missing customer IDs: keep the sale, mark as guest
df["customer_id"] = pd.to_numeric(df.customer_id).astype("Int64")
guest_orders = df.loc[df.customer_id.isna(), "order_id"].nunique()
df["is_guest"] = df.customer_id.isna()
step("10. Flag orders with no customer ID", len(df), len(df), f"{guest_orders:,} guest orders kept, flagged")

# 11. Ratings must be 1-5
df["rating"] = pd.to_numeric(df.rating)
bad = df.rating.notna() & ~df.rating.between(1, 5)
bad_orders = df.loc[bad, "order_id"].nunique()
df.loc[bad, "rating"] = np.nan
step("11. Null out-of-range ratings", len(df), len(df), f"{bad_orders} orders had ratings outside 1-5")

# 12. Missing order time: keep the sale, exclude from hourly analysis
no_time = df.loc[df.time.isna(), "order_id"].nunique()
step("12. Flag orders with no time", len(df), len(df), f"{no_time} orders kept; excluded from hourly charts")

# 13. Validation: line items must add up to the order subtotal
df["line_total"] = df.qty * df.unit_price
calc = df.groupby("order_id").agg(calc=("line_total", "sum"), reported=("order_subtotal", "first"))
mismatch = (~np.isclose(calc.calc, calc.reported)).sum()
step("13. Check lines sum to order subtotal", len(df), len(df), f"{mismatch} mismatched orders")
assert mismatch == 0

# Split into tidy tables
orders = (df.groupby("order_id")
            .agg(date=("order_date", "first"), time=("time", "first"), channel=("channel", "first"),
                 customer_id=("customer_id", "first"), is_guest=("is_guest", "first"),
                 subtotal=("order_subtotal", "first"), platform_fee=("delivery_platform_fee", "first"),
                 rating=("rating", "first"))
            .reset_index())
orders["weekday"] = orders.date.dt.day_name()
orders["hour"] = pd.to_numeric(orders.time.str[:2], errors="coerce").astype("Int64")
items = (df[["order_id", "line_no", "item_name", "category", "qty", "unit_price", "unit_cost"]]
           .rename(columns={"item_name": "item"}).sort_values(["order_id", "line_no"]))

orders.sort_values("order_id").to_csv("orders_clean.csv", index=False)
items.to_csv("order_items_clean.csv", index=False)
pd.DataFrame(log).to_csv("cleaning_log.csv", index=False)
print(f"\nRaw rows: {len(raw):,} | Clean line items: {len(items):,} | Clean orders: {len(orders):,}")
