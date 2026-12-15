-- Rebuild the pre-aggregated table for months >= :since_month (python deletes them first).
INSERT INTO agg_monthly
    (year_month, region_name, category, orders, units,
     gross_revenue, discount_amount, revenue, cost, gross_profit)
SELECT d.year_month,
       r.region_name,
       p.category,
       COUNT(*)               AS orders,          -- 1 fact row = 1 order line
       SUM(f.quantity)        AS units,
       SUM(f.gross_revenue)   AS gross_revenue,
       SUM(f.discount_amount) AS discount_amount,
       SUM(f.revenue)         AS revenue,
       SUM(f.cost)            AS cost,
       SUM(f.gross_profit)    AS gross_profit
FROM fact_sales f
JOIN dim_date    d ON d.date_key    = f.date_key
JOIN dim_region  r ON r.region_key  = f.region_key
JOIN dim_product p ON p.product_key = f.product_key
WHERE d.year_month >= :since_month
GROUP BY d.year_month, r.region_name, p.category;
