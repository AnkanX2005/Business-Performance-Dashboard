"""Step 0 - ACQUIRE: create realistic, deliberately MESSY raw CSV files.

Real projects start from ERP/CRM exports. We simulate them so the project runs
anywhere. A hidden "story" is planted in the data so the dashboard has something
real to discover:
  * From DROP_START, East-region Electronics loses ~55 % of its orders and the
    survivors are sold with +12 points of extra discount  -> volume AND price pain.
  * From 2026-08-01, Central-region Fashion loses ~30 % of its orders.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from bpd import config

REGIONS = [  # id, name, manager, share of orders
    ("R1", "North", "Rahul Verma", 0.22),
    ("R2", "South", "Priya Nair", 0.25),
    ("R3", "East", "Amit Sen", 0.20),
    ("R4", "West", "Neha Kulkarni", 0.23),
    ("R5", "Central", "Vikram Singh", 0.10),
]
# id, name, category, list price (INR), unit cost (INR), weight inside the category
PRODUCTS = [
    ("P01", "Smartphone", "Electronics", 18000, 14400, 0.35),
    ("P02", "Headphones", "Electronics", 2500, 1500, 0.35),
    ("P03", "Smart Watch", "Electronics", 6000, 4200, 0.20),
    ("P04", "Laptop", "Electronics", 52000, 44000, 0.10),
    ("P05", "Mixer Grinder", "Home", 3500, 2200, 0.25),
    ("P06", "Air Fryer", "Home", 6500, 4300, 0.20),
    ("P07", "Bedsheet Set", "Home", 1800, 900, 0.30),
    ("P08", "LED Lamp", "Home", 700, 350, 0.25),
    ("P09", "Jeans", "Fashion", 1999, 1000, 0.30),
    ("P10", "Sneakers", "Fashion", 3499, 1900, 0.25),
    ("P11", "Kurta", "Fashion", 1499, 700, 0.30),
    ("P12", "Handbag", "Fashion", 2599, 1300, 0.15),
    ("P13", "Basmati Rice 5kg", "Grocery", 750, 600, 0.30),
    ("P14", "Cooking Oil 5L", "Grocery", 900, 780, 0.25),
    ("P15", "Tea 1kg", "Grocery", 450, 330, 0.25),
    ("P16", "Dry Fruits Box", "Grocery", 1200, 850, 0.20),
]
CATEGORY_WEIGHT = {"Electronics": 0.12, "Home": 0.25, "Fashion": 0.28, "Grocery": 0.35}
SEASON = {10: 1.25, 11: 1.20, 12: 1.15, 1: 0.95, 2: 0.95}  # festive-season bump


def make_dimensions(rng: np.random.Generator):
    regions = pd.DataFrame(
        [(r[0], r[1], r[2]) for r in REGIONS], columns=["region_id", "region_name", "manager"]
    )
    products = pd.DataFrame(
        [p[:5] for p in PRODUCTS],
        columns=["product_id", "product_name", "category", "list_price", "unit_cost"],
    )
    products["weight"] = [CATEGORY_WEIGHT[p[2]] * p[5] for p in PRODUCTS]
    n = 1200
    customers = pd.DataFrame(
        {
            "customer_id": [f"C{i:05d}" for i in range(1, n + 1)],
            "segment": rng.choice(["Consumer", "SMB", "Enterprise"], n, p=[0.70, 0.22, 0.08]),
            "region_id": rng.choice([r[0] for r in REGIONS], n, p=[r[3] for r in REGIONS]),
            "signup_date": pd.to_datetime(config.START_DATE)
            - pd.to_timedelta(rng.integers(30, 900, n), unit="D"),
        }
    )
    customers["signup_date"] = customers["signup_date"].dt.strftime("%Y-%m-%d")
    return regions, products, customers


def make_orders(rng, regions, products, customers, end_date: str) -> pd.DataFrame:
    days = pd.date_range(config.START_DATE, end_date, freq="D")
    start = pd.Timestamp(config.START_DATE)
    drop_start = pd.Timestamp(config.DROP_START)
    central_fashion_start = pd.Timestamp("2026-08-01")

    region_ids = regions["region_id"].to_numpy()
    region_p = np.array([r[3] for r in REGIONS])
    prod = products.reset_index(drop=True)
    prod_p = prod["weight"].to_numpy() / prod["weight"].sum()
    cust_by_region = {
        rid: customers.loc[customers.region_id == rid, "customer_id"].to_numpy() for rid in region_ids
    }

    chunks = []
    for day in days:
        years = (day - start).days / 365
        lam = (
            config.BASE_ORDERS_PER_DAY
            * (1 + config.ANNUAL_GROWTH * years)
            * SEASON.get(day.month, 1.0)
            * (1.10 if day.dayofweek >= 5 else 1.0)
        )
        n = rng.poisson(lam)
        if n == 0:
            continue
        r_idx = rng.choice(len(region_ids), n, p=region_p)
        p_idx = rng.choice(len(prod), n, p=prod_p)
        region = region_ids[r_idx]
        category = prod["category"].to_numpy()[p_idx]
        discount = rng.choice([0.0, 0.05, 0.10, 0.15], n, p=[0.55, 0.20, 0.15, 0.10])

        keep = np.ones(n, dtype=bool)
        if day >= drop_start:  # --- the planted problem ---
            hit = (region == "R3") & (category == "Electronics")
            keep &= ~(hit & (rng.random(n) < 0.55))
            discount = np.where(hit, discount + 0.12, discount)
        if day >= central_fashion_start:
            hit2 = (region == "R5") & (category == "Fashion")
            keep &= ~(hit2 & (rng.random(n) < 0.30))
        r_idx, p_idx, region, category, discount = (a[keep] for a in (r_idx, p_idx, region, category, discount))
        n = keep.sum()
        if n == 0:
            continue

        customer = np.empty(n, dtype=object)
        for rid in np.unique(region):
            m = region == rid
            customer[m] = rng.choice(cust_by_region[rid], m.sum())
        qty = np.where(category == "Electronics", rng.choice([1, 2], n, p=[0.93, 0.07]), rng.integers(1, 5, n))
        price = prod["list_price"].to_numpy()[p_idx] * rng.normal(1.0, 0.01, n)
        chunks.append(
            pd.DataFrame(
                {
                    "order_date": day,
                    "customer_id": customer,
                    "region_name": regions.set_index("region_id").loc[region, "region_name"].to_numpy(),
                    "product_id": prod["product_id"].to_numpy()[p_idx],
                    "quantity": qty,
                    "unit_price": price.round(2),
                    "discount_pct": discount.round(2),
                    "status": rng.choice(["completed", "cancelled"], n, p=[0.94, 0.06]),
                }
            )
        )
    orders = pd.concat(chunks, ignore_index=True)
    orders.insert(0, "order_id", [f"O{i:07d}" for i in range(1, len(orders) + 1)])
    return orders


def make_messy(orders: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Inject the kinds of dirt real exports contain (own RNG so history is stable)."""
    rng = np.random.default_rng(seed + 1)
    df = orders.copy()
    n = len(df)

    def variant(name: str) -> str:
        return rng.choice([name, name.upper(), name.lower(), f" {name} "], p=[0.7, 0.1, 0.1, 0.1])

    df = df.rename(columns={"region_name": "region"})
    df["region"] = [variant(x) for x in df["region"]]
    df.loc[rng.random(n) < 0.01, "region"] = np.nan                      # missing region
    df["order_date"] = df["order_date"].dt.strftime("%Y-%m-%d")
    m = rng.random(n) < 0.05                                              # other date format
    df.loc[m, "order_date"] = pd.to_datetime(df.loc[m, "order_date"]).dt.strftime("%d/%m/%Y")
    df["unit_price"] = df["unit_price"].astype(object)
    m = rng.random(n) < 0.02                                              # "₹1,299.00" strings
    df.loc[m, "unit_price"] = [f"\u20b9{p:,.2f}" for p in df.loc[m, "unit_price"].astype(float)]
    df.loc[rng.random(n) < 0.03, "discount_pct"] = np.nan                 # missing discount
    df.loc[rng.random(n) < 0.004, "quantity"] = -1                        # impossible quantity
    dupes = df.sample(frac=0.01, random_state=seed)                       # duplicated rows
    df = pd.concat([df, dupes], ignore_index=True)
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)    # shuffle


def main(end_date: str | None = None) -> dict:
    end_date = end_date or config.END_DATE
    rng = np.random.default_rng(config.SEED)
    regions, products, customers = make_dimensions(rng)
    orders = make_orders(rng, regions, products, customers, end_date)
    messy = make_messy(orders, config.SEED)

    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    regions.to_csv(config.RAW_DIR / "regions.csv", index=False)
    products.drop(columns="weight").to_csv(config.RAW_DIR / "products.csv", index=False)
    customers.to_csv(config.RAW_DIR / "customers.csv", index=False)
    messy.to_csv(config.RAW_DIR / "orders.csv", index=False)
    return {"orders_written": len(messy), "end_date": end_date}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate messy raw CSVs")
    ap.add_argument("--end-date", default=None, help="last order date, e.g. 2026-09-30")
    print(main(ap.parse_args().end_date))
