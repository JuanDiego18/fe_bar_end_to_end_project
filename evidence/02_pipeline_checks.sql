SELECT 'bronze_pos_sales' t, COUNT(*) n FROM juandiego_dev.harvest_lane.bronze_pos_sales UNION ALL
SELECT 'silver_pos_sales', COUNT(*) FROM juandiego_dev.harvest_lane.silver_pos_sales UNION ALL
SELECT 'bronze_inventory', COUNT(*) FROM juandiego_dev.harvest_lane.bronze_inventory UNION ALL
SELECT 'silver_inventory', COUNT(*) FROM juandiego_dev.harvest_lane.silver_inventory UNION ALL
SELECT 'silver_deliveries', COUNT(*) FROM juandiego_dev.harvest_lane.silver_deliveries UNION ALL
SELECT 'gold_store_sku_daily', COUNT(*) FROM juandiego_dev.harvest_lane.gold_store_sku_daily UNION ALL
SELECT 'gold_stockout_features', COUNT(*) FROM juandiego_dev.harvest_lane.gold_stockout_features UNION ALL
SELECT 'gold_osa_kpis_daily', COUNT(*) FROM juandiego_dev.harvest_lane.gold_osa_kpis_daily;
SELECT origin.flow_name AS dataset, e.name AS expectation, SUM(e.passed_records) AS passed, SUM(e.failed_records) AS failed
FROM juandiego_dev.harvest_lane.harvest_lane_pipeline_event_log
LATERAL VIEW explode(from_json(details:flow_progress:data_quality:expectations, 'array<struct<name:string,dataset:string,passed_records:bigint,failed_records:bigint>>')) x AS e
WHERE event_type = 'flow_progress' AND details:flow_progress:data_quality:expectations IS NOT NULL
  -- latest pipeline update only (the event log keeps every update)
  AND origin.update_id = (SELECT origin.update_id FROM juandiego_dev.harvest_lane.harvest_lane_pipeline_event_log WHERE event_type = 'create_update' ORDER BY timestamp DESC LIMIT 1)
GROUP BY 1, 2 HAVING SUM(e.failed_records) > 0 OR origin.flow_name IN ('silver_pos_sales','silver_inventory') ORDER BY 1, 2;
SELECT ROUND(1 - AVG(CAST(is_stockout AS DOUBLE)), 4) AS osa_pct, ROUND(AVG(CASE WHEN is_promo THEN CAST(is_stockout AS DOUBLE) END), 4) AS stockout_rate_promo,
  ROUND(AVG(CASE WHEN NOT is_promo THEN CAST(is_stockout AS DOUBLE) END), 4) AS stockout_rate_non_promo,
  ROUND(SUM(net_sales)) AS net_sales_usd, ROUND(SUM(est_lost_sales_usd)) AS est_lost_sales_usd,
  ROUND(SUM(est_lost_sales_usd) / (SUM(net_sales) + SUM(est_lost_sales_usd)), 4) AS est_lost_share
FROM juandiego_dev.harvest_lane.gold_store_sku_daily;
WITH t AS (SELECT CAST(date AS DATE) date, store_id, sku, lost_units FROM parquet.`/Volumes/juandiego_dev/harvest_lane/raw/_simulation_truth/true_demand.parquet`)
SELECT ROUND(SUM(d.est_lost_units)) AS estimated_lost_units, SUM(t.lost_units) AS true_lost_units,
  ROUND(SUM(d.est_lost_units) / SUM(t.lost_units), 3) AS estimate_to_truth_ratio
FROM juandiego_dev.harvest_lane.gold_store_sku_daily d JOIN t USING (date, store_id, sku)
WHERE d.date >= '2025-01-01';
SELECT category, promo_discount, ROUND(promo_lift, 2) AS promo_lift, in_stock_promo_days FROM juandiego_dev.harvest_lane.gold_promo_lift WHERE promo_discount IN (0.1, 0.25, 0.35) ORDER BY 1, 2
