-- Compare two periods per region x category and split the change into
--   volume effect    = (units now - units before) * net price before
--   price/mix effect = (net price now - net price before) * units now
-- volume + price/mix = total revenue change (exactly).
WITH cur AS (
    SELECT region_name, category, SUM(revenue) revenue, SUM(units) units, SUM(orders) orders,
           SUM(gross_profit) gross_profit, SUM(gross_revenue) gross_revenue, SUM(discount_amount) discount_amount
    FROM v_agg_monthly WHERE year_month BETWEEN :cur_from AND :cur_to
    GROUP BY region_name, category),
prev AS (
    SELECT region_name, category, SUM(revenue) revenue, SUM(units) units, SUM(orders) orders,
           SUM(gross_profit) gross_profit, SUM(gross_revenue) gross_revenue, SUM(discount_amount) discount_amount
    FROM v_agg_monthly WHERE year_month BETWEEN :prev_from AND :prev_to
    GROUP BY region_name, category),
keys AS (SELECT region_name, category FROM cur UNION SELECT region_name, category FROM prev)
SELECT k.region_name, k.category,
       COALESCE(c.revenue,0)         AS cur_revenue,        COALESCE(p.revenue,0)         AS prev_revenue,
       COALESCE(c.units,0)           AS cur_units,          COALESCE(p.units,0)           AS prev_units,
       COALESCE(c.orders,0)          AS cur_orders,         COALESCE(p.orders,0)          AS prev_orders,
       COALESCE(c.gross_profit,0)    AS cur_gross_profit,   COALESCE(p.gross_profit,0)    AS prev_gross_profit,
       COALESCE(c.gross_revenue,0)   AS cur_gross_revenue,  COALESCE(p.gross_revenue,0)  AS prev_gross_revenue,
       COALESCE(c.discount_amount,0) AS cur_discount,       COALESCE(p.discount_amount,0) AS prev_discount,
       COALESCE(c.revenue,0) - COALESCE(p.revenue,0) AS revenue_delta,
       CASE WHEN COALESCE(p.units,0) > 0
            THEN (COALESCE(c.units,0) - p.units) * (p.revenue * 1.0 / p.units)
            ELSE COALESCE(c.revenue,0) END AS volume_effect,
       CASE WHEN COALESCE(p.units,0) > 0 AND COALESCE(c.units,0) > 0
            THEN (c.revenue * 1.0 / c.units - p.revenue * 1.0 / p.units) * c.units
            ELSE 0 END AS price_mix_effect
FROM keys k
LEFT JOIN cur  c ON c.region_name = k.region_name AND c.category = k.category
LEFT JOIN prev p ON p.region_name = k.region_name AND p.category = k.category;
