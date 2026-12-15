SELECT year_month, region_name, category, orders, units,
       gross_revenue, discount_amount, revenue, gross_profit
FROM v_agg_monthly
ORDER BY year_month, region_name, category;
