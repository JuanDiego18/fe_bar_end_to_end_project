SELECT 'before: entitled to ALL' AS step, region, COUNT(*) AS store_sku_days FROM juandiego_dev.harvest_lane.gold_store_sku_daily WHERE date = '2026-11-30' GROUP BY region ORDER BY region;
UPDATE juandiego_dev.harvest_lane.access_region_map SET region = 'North', can_see_unit_cost = FALSE WHERE principal = current_user();
SELECT 'as regional manager: North only' AS step, region, COUNT(*) AS store_sku_days FROM juandiego_dev.harvest_lane.gold_store_sku_daily WHERE date = '2026-11-30' GROUP BY region ORDER BY region;
SELECT 'unit cost masked' AS step, sku, unit_price, unit_cost FROM juandiego_dev.harvest_lane.dim_product ORDER BY sku LIMIT 3;
UPDATE juandiego_dev.harvest_lane.access_region_map SET region = 'ALL', can_see_unit_cost = TRUE WHERE principal = current_user();
SELECT 'restored: ALL' AS step, COUNT(DISTINCT region) AS regions_visible, MAX(unit_cost) IS NOT NULL AS cost_visible FROM juandiego_dev.harvest_lane.gold_store_sku_daily d JOIN juandiego_dev.harvest_lane.dim_product p USING (sku) WHERE d.date = '2026-11-30'
