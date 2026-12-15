"""The 'so what' writer: turns numbers into a short written summary for managers.

It is rule-based (no AI model): deterministic, auditable, and it runs on every
refresh using the SAME row-level-security view as the person reading it.
"""
from __future__ import annotations

import sqlite3


from bpd import kpis


def fmt_inr(x: float) -> str:
    """Indian-style money: 12,34,567 -> ₹12.35 L ; 1.2 crore -> ₹1.20 Cr."""
    sign = "-" if x < 0 else ""
    a = abs(x)
    if a >= 1e7:
        return f"{sign}\u20b9{a / 1e7:.2f} Cr"
    if a >= 1e5:
        return f"{sign}\u20b9{a / 1e5:.2f} L"
    return f"{sign}\u20b9{a:,.0f}"


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:+.1f}%"


def _label(period: dict, a: str, b: str) -> str:
    f, t = period[a], period[b]
    return f if f == t else f"{f} to {t}"


def generate_insights(conn: sqlite3.Connection, months: int = 3, scope_label: str = "All regions") -> str:
    latest = kpis.latest_month(conn)
    if latest is None:
        return "# So what?\n\nNo data is visible for this user yet."

    yoy = kpis.comparison_windows(latest, months, "yoy")
    seq = kpis.comparison_windows(latest, months, "previous")
    b_yoy = kpis.run_query(conn, "revenue_bridge", yoy)
    b_seq = kpis.run_query(conn, "revenue_bridge", seq)
    h_yoy, h_seq = kpis.headline(b_yoy), kpis.headline(b_seq)

    use_yoy = h_yoy["prev_revenue"] > 0                      # need last year's data to compare
    bridge, h, win = (b_yoy, h_yoy, yoy) if use_yoy else (b_seq, h_seq, seq)
    basis = "the same months last year" if use_yoy else "the previous period"
    rev_chg = kpis.pct_change(h["cur_revenue"], h["prev_revenue"])

    L = [f"# So what? Revenue review: {_label(win, 'cur_from', 'cur_to')}",
         f"*Scope: {scope_label}. Auto-generated from the warehouse; an analyst should sanity-check before sharing.*", ""]

    # 1 headline ---------------------------------------------------------------
    L += ["## 1. Headline",
          f"- Revenue was **{fmt_inr(h['cur_revenue'])}**, {_pct(rev_chg)} versus {basis} ({fmt_inr(h['prev_revenue'])}).",
          f"- Versus the immediately preceding {months} months it is {_pct(kpis.pct_change(h_seq['cur_revenue'], h_seq['prev_revenue']))}"
          " (festive-season months can flatter this comparison).",
          f"- Gross margin {h['cur_margin_pct']:.1f}% ({h['cur_margin_pct'] - h['prev_margin_pct']:+.1f} pts); "
          f"discount rate {h['cur_discount_pct']:.1f}% ({h['cur_discount_pct'] - h['prev_discount_pct']:+.1f} pts); "
          f"average order value {fmt_inr(h['cur_aov'])} ({_pct(kpis.pct_change(h['cur_aov'], h['prev_aov']))}).", ""]

    # 2 where ------------------------------------------------------------------
    decliners = bridge[bridge["revenue_delta"] < 0].sort_values("revenue_delta").head(3)
    total_decline = bridge.loc[bridge["revenue_delta"] < 0, "revenue_delta"].sum()
    L.append("## 2. Where the loss is concentrated")
    if decliners.empty:
        L += ["No region/category combination is below its comparison period.", ""]
    else:
        for _, r in decliners.iterrows():
            share = r["revenue_delta"] / total_decline * 100 if total_decline else 0
            chg = kpis.pct_change(r["cur_revenue"], r["prev_revenue"])
            L.append(f"- **{r['region_name']} / {r['category']}**: {fmt_inr(r['revenue_delta'])} ({_pct(chg)}), "
                     f"{share:.0f}% of all gross declines.")
        top3 = decliners["revenue_delta"].sum() / total_decline * 100 if total_decline else 0
        L += [f"- Together these three explain **{top3:.0f}%** of all declines. The rest of the business is comparatively healthy.", ""]

        # 3 why ----------------------------------------------------------------
        L.append("## 3. Why: fewer sales or lower prices?")
        for _, r in decliners.iterrows():
            kind = "volume (fewer units sold)" if abs(r["volume_effect"]) >= abs(r["price_mix_effect"]) else "price/discount/mix"
            L.append(f"- {r['region_name']} / {r['category']}: volume {fmt_inr(r['volume_effect'])}, "
                     f"price/mix {fmt_inr(r['price_mix_effect'])}. Main driver is **{kind}**.")
        L.append("")

        # 4 actions ------------------------------------------------------------
        L.append("## 4. Suggested actions")
        r0 = decliners.iloc[0]
        d_cur = r0["cur_discount"] / r0["cur_gross_revenue"] * 100 if r0["cur_gross_revenue"] else 0.0
        d_prev = r0["prev_discount"] / r0["prev_gross_revenue"] * 100 if r0["prev_gross_revenue"] else 0.0
        disc_up = d_cur > d_prev + 1.0                      # is the worst segment discounting harder?
        if abs(r0["volume_effect"]) >= abs(r0["price_mix_effect"]):
            L.append(f"1. **Investigate demand loss in {r0['region_name']} / {r0['category']}**: stock-outs, competitor pricing, "
                     "marketing spend, distributor changes. Units fell sharply, so the core problem is lost demand rather than a lower price per unit.")
        else:
            L.append(f"1. **Review pricing in {r0['region_name']} / {r0['category']}**: revenue per unit has dropped.")
        if disc_up:
            L.append(f"2. **Audit discounting in {r0['region_name']} / {r0['category']}**: the discount rate there rose from "
                     f"{d_prev:.1f}% to {d_cur:.1f}%, yet units still fell. Discounts are not buying growth.")
        else:
            L.append("2. Keep discount policy under watch; it is not the main problem right now.")
        L.append("3. Re-run this review weekly; escalate if the top-3 share of declines keeps rising.")
        L.append("")

    L += ["## 5. Caveats",
          "- Revenue is net of discounts and excludes cancelled orders; see data/processed/quality_report.json for cleaning counts.",
          "- Volume vs price/mix is an arithmetic split (it cannot prove causes); treat it as a pointer for investigation."]
    return "\n".join(L)
