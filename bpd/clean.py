"""Step 1 - CLEAN: turn messy raw CSVs into trustworthy tables with pandas.

Rule of this module: never silently drop data. Every fix or removal is COUNTED
and written to data/processed/quality_report.json so people can audit it.
"""
from __future__ import annotations

import json

import pandas as pd

from bpd import config


def load_raw() -> dict[str, pd.DataFrame]:
    """Read the four raw CSVs. dtype=str keeps messy values (like '₹1,299') intact."""
    return {
        name: pd.read_csv(config.RAW_DIR / f"{name}.csv", dtype=str)
        for name in ("orders", "products", "customers", "regions")
    }


def _parse_dates(s: pd.Series) -> pd.Series:
    """Accept ISO (2026-03-04) first; whatever fails is retried as day/month/year."""
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(dmy)


def _parse_money(s: pd.Series) -> pd.Series:
    """'₹1,299.00' -> 1299.0 ; anything unreadable -> NaN."""
    return pd.to_numeric(s.astype(str).str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")


def clean_dimensions(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    regions = raw["regions"].apply(lambda c: c.str.strip()).drop_duplicates("region_id")
    products = raw["products"].apply(lambda c: c.str.strip()).drop_duplicates("product_id").copy()
    products["list_price"] = pd.to_numeric(products["list_price"])
    products["unit_cost"] = pd.to_numeric(products["unit_cost"])
    customers = raw["customers"].apply(lambda c: c.str.strip()).drop_duplicates("customer_id")
    return {"regions": regions, "products": products, "customers": customers}


def clean_orders(raw_orders: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    report: dict[str, int] = {"rows_raw": len(raw_orders)}
    df = raw_orders.copy()
    df.columns = [c.strip().lower() for c in df.columns]

    # 1. duplicates -------------------------------------------------------------
    before = len(df)
    df = df.drop_duplicates()
    report["exact_duplicates_removed"] = before - len(df)
    before = len(df)
    df = df.drop_duplicates("order_id", keep="first")
    report["duplicate_order_ids_removed"] = before - len(df)

    # 2. fixes (counted, not dropped) -------------------------------------------
    report["dates_in_dmy_format_fixed"] = int(df["order_date"].str.contains("/", na=False).sum())
    report["prices_with_symbols_fixed"] = int(df["unit_price"].str.contains(r"[^0-9.]", na=False).sum())
    report["missing_discount_filled_with_0"] = int(df["discount_pct"].isna().sum())

    df["order_date"] = _parse_dates(df["order_date"])
    df["unit_price"] = _parse_money(df["unit_price"])
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["discount_pct"] = pd.to_numeric(df["discount_pct"], errors="coerce").fillna(0).clip(0, 0.9)

    # region: normalise spelling, then fill blanks from the customer's home region
    name_to_id = dict(zip(dims["regions"]["region_name"], dims["regions"]["region_id"]))
    cust_region = dims["customers"].set_index("customer_id")["region_id"]
    region_id = df["region"].str.strip().str.title().map(name_to_id)
    report["region_missing_filled_from_customer"] = int(region_id.isna().sum())
    df["region_id"] = region_id.fillna(df["customer_id"].map(cust_region))

    # 3. rows that must be removed (each reason counted separately) ---------------
    def drop(mask: pd.Series, reason: str) -> None:
        nonlocal df
        report[reason] = int(mask.sum())
        df = df[~mask]

    drop(df["order_date"].isna(), "dropped_unreadable_date")
    drop(~(df["quantity"] > 0), "dropped_non_positive_quantity")
    drop(~(df["unit_price"] > 0), "dropped_non_positive_price")
    drop(~df["product_id"].isin(dims["products"]["product_id"]), "dropped_unknown_product")
    drop(~df["customer_id"].isin(dims["customers"]["customer_id"]), "dropped_unknown_customer")
    drop(df["region_id"].isna(), "dropped_unknown_region")
    drop(df["status"].str.strip().str.lower() != "completed", "dropped_cancelled_orders")

    # 4. derive money columns -----------------------------------------------------
    cost = df["product_id"].map(dims["products"].set_index("product_id")["unit_cost"])
    df["quantity"] = df["quantity"].astype(int)
    df["gross_revenue"] = (df["quantity"] * df["unit_price"]).round(2)
    df["discount_amount"] = (df["gross_revenue"] * df["discount_pct"]).round(2)
    df["revenue"] = (df["gross_revenue"] - df["discount_amount"]).round(2)
    df["cost"] = (df["quantity"] * cost).round(2)
    df["gross_profit"] = (df["revenue"] - df["cost"]).round(2)
    df["order_date"] = df["order_date"].dt.strftime("%Y-%m-%d")

    fact = df[
        ["order_id", "order_date", "customer_id", "region_id", "product_id", "quantity", "unit_price",
         "discount_pct", "gross_revenue", "discount_amount", "revenue", "cost", "gross_profit"]
    ].sort_values("order_date").reset_index(drop=True)
    report["rows_clean"] = len(fact)
    return fact, report


def clean_all(raw: dict[str, pd.DataFrame]) -> dict:
    dims = clean_dimensions(raw)
    fact, report = clean_orders(raw["orders"], dims)
    return {**dims, "fact_orders": fact, "report": report}


def save_processed(cleaned: dict) -> None:
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for name in ("regions", "products", "customers", "fact_orders"):
        cleaned[name].to_csv(config.PROCESSED_DIR / f"{name}.csv", index=False)
    (config.PROCESSED_DIR / "quality_report.json").write_text(json.dumps(cleaned["report"], indent=2))
