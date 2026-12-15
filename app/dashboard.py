"""Step 4 - VISUALS: Streamlit dashboard. Run:  PYTHONPATH=. streamlit run app/dashboard.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so `import bpd` works

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from bpd import config, insights, kpis, security, warehouse
from bpd.insights import fmt_inr

st.set_page_config(page_title="Business Performance Dashboard", layout="wide")


def open_conn(user_id: str):
    """One connection per request, with this user's RLS views attached."""
    conn = warehouse.connect()
    security.apply_rls(conn, user_id)
    return conn


@st.cache_data(ttl=300, show_spinner=False)
def query(user_id: str, name: str, params: tuple = ()) -> pd.DataFrame:
    conn = open_conn(user_id)
    try:
        return kpis.run_query(conn, name, dict(params))
    finally:
        conn.close()


@st.cache_data(ttl=300, show_spinner=False)
def so_what(user_id: str, months: int, scope: str) -> str:
    conn = open_conn(user_id)
    try:
        return insights.generate_insights(conn, months, scope)
    finally:
        conn.close()


if not config.DB_PATH.exists():
    st.error("Warehouse not found. Run `python -m bpd.pipeline --generate --full-refresh` first.")
    st.stop()

# ---------------- sidebar ----------------
st.sidebar.title("Controls")
user_id = st.sidebar.selectbox("Sign in as (demo)", list(config.USERS), format_func=lambda u: config.USERS[u]["label"])
months = st.sidebar.slider("Months in comparison window", 1, 6, 3)
mode = st.sidebar.radio("Compare with", ["yoy", "previous"],
                        format_func=lambda m: "Same months last year" if m == "yoy" else "Previous period")
if st.sidebar.button("Clear cache / reload"):
    st.cache_data.clear()
st.sidebar.caption("Demo login only. Production needs real authentication (SSO).")

conn = open_conn(user_id)
regions = security.allowed_regions(conn, user_id)
latest = kpis.latest_month(conn)
conn.close()
scope = "All regions" if len(regions) > 1 else regions[0]

st.title("Business Performance Dashboard")
st.caption(f"Viewing: **{scope}**  |  Latest month in warehouse: **{latest}**")

win = kpis.comparison_windows(latest, months, mode)
bridge = query(user_id, "revenue_bridge", tuple(win.items()))
trend = query(user_id, "monthly_trend")
by_rc = query(user_id, "monthly_by_region_category")
h = kpis.headline(bridge)

tab1, tab2, tab3, tab4, tab5 = st.tabs(["1 Overview", "2 Where", "3 What", "4 Why", "5 So what / Pipeline"])

# ---------------- 1 overview ----------------
with tab1:
    st.caption(f"Window {win['cur_from']} to {win['cur_to']} vs {win['prev_from']} to {win['prev_to']}")
    c = st.columns(5)
    c[0].metric("Revenue", fmt_inr(h["cur_revenue"]), f"{kpis.pct_change(h['cur_revenue'], h['prev_revenue']) or 0:+.1f}%")
    c[1].metric("Gross margin", f"{h['cur_margin_pct']:.1f}%", f"{h['cur_margin_pct'] - h['prev_margin_pct']:+.1f} pts")
    c[2].metric("Orders", f"{h['cur_orders']:,.0f}", f"{kpis.pct_change(h['cur_orders'], h['prev_orders']) or 0:+.1f}%")
    c[3].metric("Avg order value", fmt_inr(h["cur_aov"]), f"{kpis.pct_change(h['cur_aov'], h['prev_aov']) or 0:+.1f}%")
    c[4].metric("Discount rate", f"{h['cur_discount_pct']:.1f}%", f"{h['cur_discount_pct'] - h['prev_discount_pct']:+.1f} pts",
                delta_color="inverse")
    fig = px.line(trend, x="year_month", y="revenue", markers=True, title="Monthly revenue")
    st.plotly_chart(fig, width="stretch")
    yoy = trend.dropna(subset=["yoy_pct"])
    if not yoy.empty:
        fig = px.bar(yoy, x="year_month", y="yoy_pct", title="Revenue growth vs same month last year (%)",
                     color=yoy["yoy_pct"] < 0, color_discrete_map={True: "#d62728", False: "#2ca02c"})
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, width="stretch")

# ---------------- 2 where ----------------
with tab2:
    st.subheader("Where is revenue changing? (region x category)")
    pivot = bridge.pivot_table(index="region_name", columns="category", values="revenue_delta", aggfunc="sum")
    fig = px.imshow(pivot / 1e5, text_auto=".1f", color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
                    labels=dict(color="Change (₹ lakh)"), aspect="auto")
    st.plotly_chart(fig, width="stretch")
    a, b = st.columns(2)
    reg = bridge.groupby("region_name", as_index=False)["revenue_delta"].sum().sort_values("revenue_delta")
    a.plotly_chart(px.bar(reg, x="revenue_delta", y="region_name", orientation="h", title="Change by region (₹)"), width="stretch")
    cat = bridge.groupby("category", as_index=False)["revenue_delta"].sum().sort_values("revenue_delta")
    b.plotly_chart(px.bar(cat, x="revenue_delta", y="category", orientation="h", title="Change by category (₹)"), width="stretch")

# ---------------- 3 what ----------------
with tab3:
    st.subheader("Which products? Volume vs price")
    prod = query(user_id, "product_bridge", tuple(win.items()))
    worst = prod.sort_values("revenue_delta").head(10).copy()
    worst["label"] = worst["region_name"] + " / " + worst["product_name"]
    fig = go.Figure()
    fig.add_bar(y=worst["label"], x=worst["volume_effect"], name="Volume effect", orientation="h")
    fig.add_bar(y=worst["label"], x=worst["price_mix_effect"], name="Price/mix effect", orientation="h")
    fig.update_layout(barmode="relative", title="Top 10 revenue decliners, split into volume and price/mix (₹)",
                      yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig, width="stretch")
    st.dataframe(worst.drop(columns="label").round(3), width="stretch")

# ---------------- 4 why ----------------
with tab4:
    st.subheader("Health indicators")
    m = by_rc.groupby(["year_month", "region_name"], as_index=False)[["revenue", "gross_profit", "gross_revenue", "discount_amount"]].sum()
    m["margin_pct"] = m["gross_profit"] / m["revenue"] * 100
    m["discount_pct"] = m["discount_amount"] / m["gross_revenue"] * 100
    a, b = st.columns(2)
    a.plotly_chart(px.line(m, x="year_month", y="discount_pct", color="region_name", title="Discount rate by region (%)"), width="stretch")
    b.plotly_chart(px.line(m, x="year_month", y="margin_pct", color="region_name", title="Gross margin by region (%)"), width="stretch")
    cust = query(user_id, "customers_monthly")
    a, b = st.columns(2)
    a.plotly_chart(px.line(cust, x="year_month", y="active_customers", markers=True, title="Active customers per month"), width="stretch")
    b.plotly_chart(px.line(trend, x="year_month", y="aov", markers=True, title="Average order value (₹)"), width="stretch")
    ec = by_rc[by_rc["category"] == "Electronics"]
    st.plotly_chart(px.line(ec, x="year_month", y="revenue", color="region_name", title="Electronics revenue by region (₹)"), width="stretch")

# ---------------- 5 so what / pipeline ----------------
with tab5:
    st.markdown(so_what(user_id, months, scope))
    st.divider()
    st.subheader("Pipeline health")
    conn = warehouse.connect()
    runs = pd.read_sql("SELECT * FROM etl_run_log ORDER BY run_id DESC LIMIT 10", conn)
    conn.close()
    st.dataframe(runs, width="stretch")
    qr = config.PROCESSED_DIR / "quality_report.json"
    if qr.exists():
        st.json(json.loads(qr.read_text()), expanded=False)
