-- Harvest Lane Markets | Lakeflow Declarative Pipeline | GOLD
-- Business-ready tables: dense daily fact, stockout & lost-sales KPIs, supplier performance,
-- and the feature table used by the stockout-risk model.

-- Dense store x SKU x day grid. POS has no row when nothing sold, so zero-sale days are filled in here.
CREATE OR REFRESH MATERIALIZED VIEW gold_store_sku_day_base
COMMENT 'Dense store x SKU x day grid with sales, on-hand inventory, promotions and receipts (helper for gold_store_sku_daily).'
TBLPROPERTIES ('quality' = 'gold')
AS WITH cal AS (
  SELECT explode(sequence(MIN(business_date), MAX(business_date), INTERVAL 1 DAY)) AS date FROM silver_pos_sales
), grid AS (
  SELECT c.date, s.store_id, s.region, p.sku, p.category, p.unit_price, p.supplier_id
  FROM cal c CROSS JOIN dim_store s CROSS JOIN dim_product p
), promo AS (
  SELECT g.date, g.store_id, g.sku, MAX(pr.discount_pct) AS promo_discount
  FROM grid g JOIN silver_promotions pr
    ON pr.sku = g.sku AND pr.region = g.region AND g.date BETWEEN pr.start_date AND pr.end_date
  GROUP BY ALL
), received AS (
  SELECT delivered_date AS date, store_id, sku, SUM(qty_received) AS units_received
  FROM silver_deliveries WHERE status = 'DELIVERED' GROUP BY ALL
)
SELECT g.date, g.store_id, g.region, g.sku, g.category, g.supplier_id, g.unit_price,
  COALESCE(s.units_sold, 0) AS units_sold,
  COALESCE(s.net_sales, 0) AS net_sales,
  i.on_hand_units,
  i.on_hand_units IS NULL AS inventory_missing,
  COALESCE(i.on_hand_units = 0, FALSE) AS is_stockout,
  COALESCE(pm.promo_discount, 0) AS promo_discount,
  pm.promo_discount IS NOT NULL AS is_promo,
  COALESCE(r.units_received, 0) AS units_received
FROM grid g
LEFT JOIN silver_pos_sales s ON s.business_date = g.date AND s.store_id = g.store_id AND s.sku = g.sku
LEFT JOIN silver_inventory i ON i.snapshot_date = g.date AND i.store_id = g.store_id AND i.sku = g.sku
LEFT JOIN promo pm ON pm.date = g.date AND pm.store_id = g.store_id AND pm.sku = g.sku
LEFT JOIN received r ON r.date = g.date AND r.store_id = g.store_id AND r.sku = g.sku;

-- Promotion lift learned from history (in-stock days only), by category and discount level.
CREATE OR REFRESH MATERIALIZED VIEW gold_promo_lift
COMMENT 'Observed promotion lift (promo vs non-promo average daily units on in-stock days) by category and discount level.'
TBLPROPERTIES ('quality' = 'gold')
AS WITH base AS (
  SELECT category, AVG(units_sold) AS avg_units_non_promo
  FROM gold_store_sku_day_base WHERE NOT is_stockout AND NOT is_promo GROUP BY category
)
SELECT d.category, d.promo_discount, AVG(d.units_sold) / MAX(b.avg_units_non_promo) AS promo_lift, COUNT(*) AS in_stock_promo_days
FROM gold_store_sku_day_base d JOIN base b USING (category)
WHERE d.is_promo AND NOT d.is_stockout
GROUP BY d.category, d.promo_discount;

-- Daily fact with stockout flags and estimated lost sales.
-- Lost demand is never observed in POS, so it is estimated: the SKU's recent in-stock, non-promo
-- daily rate (prior 28 days) x the learned promo lift, minus what actually sold that day.
CREATE OR REFRESH MATERIALIZED VIEW gold_store_sku_daily
WITH ROW FILTER ${catalog}.${schema}.region_row_filter ON (region)
COMMENT 'Store x SKU x day fact: sales, on-hand, promo, receipts, stockout flag and estimated lost sales (units and USD).'
TBLPROPERTIES ('quality' = 'gold')
AS WITH b AS (
  SELECT *,
    AVG(CASE WHEN NOT is_stockout AND NOT is_promo THEN units_sold END)
      OVER (PARTITION BY store_id, sku ORDER BY date ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING) AS baseline_daily_units
  FROM gold_store_sku_day_base
)
SELECT b.*,
  b.baseline_daily_units * COALESCE(l.promo_lift, 1.0) AS expected_daily_units,
  CASE WHEN b.is_stockout THEN GREATEST(b.baseline_daily_units * COALESCE(l.promo_lift, 1.0) - b.units_sold, 0) ELSE 0 END AS est_lost_units,
  CASE WHEN b.is_stockout THEN GREATEST(b.baseline_daily_units * COALESCE(l.promo_lift, 1.0) - b.units_sold, 0)
       * b.unit_price * (1 - b.promo_discount) ELSE 0 END AS est_lost_sales_usd
FROM b LEFT JOIN gold_promo_lift l ON l.category = b.category AND l.promo_discount = b.promo_discount AND b.is_promo;

-- Business KPIs: on-shelf availability (OSA) and lost sales by day, region and category.
CREATE OR REFRESH MATERIALIZED VIEW gold_osa_kpis_daily
WITH ROW FILTER ${catalog}.${schema}.region_row_filter ON (region)
COMMENT 'On-shelf availability (OSA %), stockouts and estimated lost sales by date, region and category.'
TBLPROPERTIES ('quality' = 'gold')
AS SELECT date, region, category,
  COUNT(*) AS store_sku_days,
  SUM(CAST(is_stockout AS INT)) AS stockout_days,
  1 - AVG(CAST(is_stockout AS DOUBLE)) AS osa_pct,
  SUM(CAST(is_stockout AND is_promo AS INT)) AS promo_stockout_days,
  SUM(net_sales) AS net_sales_usd,
  SUM(est_lost_sales_usd) AS est_lost_sales_usd
FROM gold_store_sku_daily GROUP BY date, region, category;

-- Supplier reliability, trailing 90 days, for every calendar date (days without deliveries count as zero).
CREATE OR REFRESH MATERIALIZED VIEW gold_supplier_performance_daily
COMMENT 'Supplier on-time and fill rate over the trailing 90 days of deliveries, as of each calendar date.'
TBLPROPERTIES ('quality' = 'gold')
AS WITH cal AS (
  SELECT explode(sequence(MIN(date), MAX(date), INTERVAL 1 DAY)) AS date FROM gold_store_sku_day_base
), daily AS (
  SELECT supplier_id, delivered_date AS date, COUNT(*) AS deliveries,
    SUM(CAST(NOT is_late AS INT)) AS on_time, SUM(qty_received) AS received, SUM(qty_ordered) AS ordered
  FROM silver_deliveries WHERE status = 'DELIVERED' GROUP BY ALL
), grid AS (
  SELECT s.supplier_id, c.date, COALESCE(d.deliveries, 0) AS deliveries, COALESCE(d.on_time, 0) AS on_time,
    COALESCE(d.received, 0) AS received, COALESCE(d.ordered, 0) AS ordered
  FROM dim_supplier s CROSS JOIN cal c LEFT JOIN daily d ON d.supplier_id = s.supplier_id AND d.date = c.date
)
SELECT supplier_id, date,
  SUM(on_time) OVER w / NULLIF(SUM(deliveries) OVER w, 0) AS on_time_rate_90d,
  SUM(received) OVER w / NULLIF(SUM(ordered) OVER w, 0) AS fill_rate_90d,
  SUM(deliveries) OVER w AS deliveries_90d
FROM grid
WINDOW w AS (PARTITION BY supplier_id ORDER BY date ROWS BETWEEN 89 PRECEDING AND CURRENT ROW);

-- Open purchase-order units due within 7 days, as of each date (what is already on its way).
CREATE OR REFRESH MATERIALIZED VIEW gold_open_po_daily
COMMENT 'Units on open purchase orders expected within the next 7 days, per store x SKU, as of each date.'
TBLPROPERTIES ('quality' = 'gold')
AS WITH last_day AS (SELECT MAX(date) AS d FROM gold_store_sku_day_base),
open_days AS (
  SELECT po.store_id, po.sku, po.qty_ordered, po.expected_date,
    explode(sequence(po.order_date, COALESCE(date_sub(po.delivered_date, 1), (SELECT d FROM last_day)), INTERVAL 1 DAY)) AS as_of_date
  FROM silver_deliveries po
  WHERE po.order_date < COALESCE(po.delivered_date, (SELECT d FROM last_day) + 1)
)
SELECT store_id, sku, as_of_date, SUM(qty_ordered) AS open_po_units_due_7d
FROM open_days WHERE expected_date <= date_add(as_of_date, 7)
GROUP BY ALL;

-- Model features as of each date + label: will this store x SKU stock out in the next 7 days?
CREATE OR REFRESH MATERIALIZED VIEW gold_stockout_features
COMMENT 'Features for the 7-day stockout-risk model, one row per store x SKU x date. label_stockout_next_7d is NULL when the next 7 days are not yet known (scoring rows).'
TBLPROPERTIES ('quality' = 'gold')
AS WITH f AS (
  SELECT d.date, d.store_id, d.region, d.sku, d.category, d.supplier_id, d.unit_price, d.is_stockout, d.is_promo,
    d.promo_discount, d.units_sold,
    LAST_VALUE(d.on_hand_units, TRUE) OVER (PARTITION BY d.store_id, d.sku ORDER BY d.date ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS on_hand_units,
    d.inventory_missing,
    AVG(d.units_sold) OVER (PARTITION BY d.store_id, d.sku ORDER BY d.date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS avg_units_7d,
    AVG(d.units_sold) OVER (PARTITION BY d.store_id, d.sku ORDER BY d.date ROWS BETWEEN 27 PRECEDING AND CURRENT ROW) AS avg_units_28d,
    SUM(CAST(d.is_stockout AS INT)) OVER (PARTITION BY d.store_id, d.sku ORDER BY d.date ROWS BETWEEN 27 PRECEDING AND CURRENT ROW) AS stockout_days_28d,
    MAX(CAST(d.is_stockout AS INT)) OVER (PARTITION BY d.store_id, d.sku ORDER BY d.date ROWS BETWEEN 1 FOLLOWING AND 7 FOLLOWING) AS stockout_next_7d,
    COUNT(*) OVER (PARTITION BY d.store_id, d.sku ORDER BY d.date ROWS BETWEEN 1 FOLLOWING AND 7 FOLLOWING) AS future_days_known
  FROM gold_store_sku_daily d
), promo_ahead AS (
  SELECT g.date, g.store_id, g.sku, MAX(pr.discount_pct) AS promo_next_7d_discount,
    MIN(DATEDIFF(GREATEST(pr.start_date, date_add(g.date, 1)), g.date)) AS days_to_next_promo
  FROM (SELECT DISTINCT date, store_id, region, sku FROM gold_store_sku_day_base) g
  JOIN silver_promotions pr ON pr.sku = g.sku AND pr.region = g.region
   AND pr.start_date <= date_add(g.date, 7) AND pr.end_date >= date_add(g.date, 1)
  GROUP BY ALL
)
SELECT f.date, f.store_id, f.region, f.sku, f.category, f.supplier_id,
  s.format AS store_format, s.size_factor,
  p.is_perishable, p.shelf_life_days, p.case_pack, p.unit_price,
  dayofweek(f.date) AS day_of_week,
  f.on_hand_units, f.inventory_missing, f.avg_units_7d, f.avg_units_28d,
  CASE WHEN f.avg_units_7d > 0 THEN f.on_hand_units / f.avg_units_7d END AS days_of_supply,
  f.avg_units_7d / NULLIF(f.avg_units_28d, 0) AS sales_trend_7v28,
  f.stockout_days_28d, CAST(f.is_stockout AS INT) AS is_stockout_today,
  CAST(f.is_promo AS INT) AS is_promo_today, f.promo_discount AS promo_discount_today,
  COALESCE(pa.promo_next_7d_discount, 0) AS promo_next_7d_discount,
  COALESCE(pa.days_to_next_promo, 99) AS days_to_next_promo,
  COALESCE(op.open_po_units_due_7d, 0) AS open_po_units_due_7d,
  (COALESCE(f.on_hand_units, 0) + COALESCE(op.open_po_units_due_7d, 0)) / NULLIF(f.avg_units_7d * 7, 0) AS coverage_ratio_7d,
  sp.on_time_rate_90d AS supplier_on_time_rate_90d, sp.fill_rate_90d AS supplier_fill_rate_90d,
  su.contracted_lead_time_days,
  CASE WHEN f.future_days_known = 7 THEN f.stockout_next_7d END AS label_stockout_next_7d
FROM f
JOIN dim_store s ON s.store_id = f.store_id
JOIN dim_product p ON p.sku = f.sku
JOIN dim_supplier su ON su.supplier_id = f.supplier_id
LEFT JOIN promo_ahead pa ON pa.date = f.date AND pa.store_id = f.store_id AND pa.sku = f.sku
LEFT JOIN gold_open_po_daily op ON op.as_of_date = f.date AND op.store_id = f.store_id AND op.sku = f.sku
LEFT JOIN gold_supplier_performance_daily sp ON sp.supplier_id = f.supplier_id AND sp.date = f.date;
