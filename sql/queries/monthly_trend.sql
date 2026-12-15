-- Company KPI trend by month with MoM and YoY growth (window functions: LAG).
WITH m AS (
    SELECT year_month,
           SUM(revenue)         AS revenue,
           SUM(gross_profit)    AS gross_profit,
           SUM(orders)          AS orders,
           SUM(units)           AS units,
           SUM(gross_revenue)   AS gross_revenue,
           SUM(discount_amount) AS discount_amount
    FROM v_agg_monthly
    GROUP BY year_month
)
SELECT year_month, revenue, gross_profit,
       ROUND(100.0 * gross_profit / revenue, 2)         AS margin_pct,
       orders, units,
       ROUND(revenue * 1.0 / orders, 2)                 AS aov,
       ROUND(100.0 * discount_amount / gross_revenue, 2) AS discount_rate_pct,
       ROUND(100.0 * (revenue - LAG(revenue)     OVER (ORDER BY year_month))
                   / LAG(revenue)     OVER (ORDER BY year_month), 2) AS mom_pct,
       ROUND(100.0 * (revenue - LAG(revenue, 12) OVER (ORDER BY year_month))
                   / LAG(revenue, 12) OVER (ORDER BY year_month), 2) AS yoy_pct
FROM m
ORDER BY year_month;
