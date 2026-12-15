-- Same idea as revenue_bridge, but at product level (reads the detail view).
WITH cur AS (
    SELECT region_name, category, product_name, SUM(revenue) revenue, SUM(quantity) units,
           SUM(gross_revenue) gross_revenue, SUM(discount_amount) discount_amount
    FROM v_sales_detail WHERE year_month BETWEEN :cur_from AND :cur_to
    GROUP BY region_name, category, product_name),
prev AS (
    SELECT region_name, category, product_name, SUM(revenue) revenue, SUM(quantity) units,
           SUM(gross_revenue) gross_revenue, SUM(discount_amount) discount_amount
    FROM v_sales_detail WHERE year_month BETWEEN :prev_from AND :prev_to
    GROUP BY region_name, category, product_name),
keys AS (SELECT region_name, category, product_name FROM cur UNION SELECT region_name, category, product_name FROM prev)
SELECT k.region_name, k.category, k.product_name,
       COALESCE(c.revenue,0) AS cur_revenue, COALESCE(p.revenue,0) AS prev_revenue,
       COALESCE(c.units,0)   AS cur_units,   COALESCE(p.units,0)   AS prev_units,
       COALESCE(c.discount_amount,0) * 1.0 / NULLIF(c.gross_revenue,0) AS cur_discount_rate,
       COALESCE(p.discount_amount,0) * 1.0 / NULLIF(p.gross_revenue,0) AS prev_discount_rate,
       COALESCE(c.revenue,0) - COALESCE(p.revenue,0) AS revenue_delta,
       CASE WHEN COALESCE(p.units,0) > 0
            THEN (COALESCE(c.units,0) - p.units) * (p.revenue * 1.0 / p.units)
            ELSE COALESCE(c.revenue,0) END AS volume_effect,
       CASE WHEN COALESCE(p.units,0) > 0 AND COALESCE(c.units,0) > 0
            THEN (c.revenue * 1.0 / c.units - p.revenue * 1.0 / p.units) * c.units
            ELSE 0 END AS price_mix_effect
FROM keys k
LEFT JOIN cur  c ON c.region_name = k.region_name AND c.category = k.category AND c.product_name = k.product_name
LEFT JOIN prev p ON p.region_name = k.region_name AND p.category = k.category AND p.product_name = k.product_name;
