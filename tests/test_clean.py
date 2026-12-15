import pandas as pd

from bpd import clean


def _dims():
    return clean.clean_dimensions({
        "regions": pd.DataFrame({"region_id": ["R1", "R2"], "region_name": ["North", "South"], "manager": ["a", "b"]}),
        "products": pd.DataFrame({"product_id": ["P1"], "product_name": ["X"], "category": ["Home"], "list_price": ["100"], "unit_cost": ["60"]}),
        "customers": pd.DataFrame({"customer_id": ["C1", "C2"], "segment": ["SMB", "SMB"], "region_id": ["R1", "R2"], "signup_date": ["2024-01-01"] * 2}),
    })


def _orders(rows):
    cols = ["order_id", "order_date", "customer_id", "region", "product_id", "quantity", "unit_price", "discount_pct", "status"]
    return pd.DataFrame(rows, columns=cols)


def test_cleaning_rules_and_counts():
    raw = _orders([
        ["O1", "2026-01-05", "C1", " NORTH ", "P1", "2", "₹1,000.00", "0.1", "completed"],   # price symbol + region case
        ["O1", "2026-01-05", "C1", " NORTH ", "P1", "2", "₹1,000.00", "0.1", "completed"],   # exact duplicate
        ["O2", "07/01/2026", "C2", None, "P1", "1", "100", None, "completed"],                # dmy date, region blank, discount blank
        ["O3", "2026-01-08", "C1", "north", "P1", "-1", "100", "0", "completed"],             # bad quantity
        ["O4", "2026-01-09", "C1", "north", "P1", "1", "100", "0", "cancelled"],              # cancelled
    ])
    fact, rep = clean.clean_orders(raw, _dims())
    assert rep["exact_duplicates_removed"] == 1
    assert rep["dropped_non_positive_quantity"] == 1
    assert rep["dropped_cancelled_orders"] == 1
    assert rep["dates_in_dmy_format_fixed"] == 1
    assert rep["region_missing_filled_from_customer"] == 1
    assert list(fact["order_id"]) == ["O1", "O2"]
    o1 = fact.set_index("order_id").loc["O1"]
    assert o1["gross_revenue"] == 2000 and o1["revenue"] == 1800 and o1["gross_profit"] == 1800 - 120
    o2 = fact.set_index("order_id").loc["O2"]
    assert o2["order_date"] == "2026-01-07" and o2["region_id"] == "R2" and o2["discount_pct"] == 0
