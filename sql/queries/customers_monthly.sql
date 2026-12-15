-- Distinct customers cannot be added up from pre-aggregates, so read the detail view.
SELECT year_month,
       COUNT(DISTINCT customer_key)                        AS active_customers,
       COUNT(*)                                            AS orders,
       ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT customer_key), 2) AS orders_per_customer
FROM v_sales_detail
GROUP BY year_month
ORDER BY year_month;
