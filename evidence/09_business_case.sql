SELECT ROUND(SUM(net_sales)) AS net_sales_12m_usd, ROUND(SUM(est_lost_sales_usd)) AS est_lost_sales_12m_usd,
  ROUND(SUM(est_lost_sales_usd) / (SUM(net_sales) + SUM(est_lost_sales_usd)), 4) AS lost_share_of_demand,
  ROUND(SUM(CASE WHEN is_promo THEN est_lost_sales_usd END) / SUM(est_lost_sales_usd), 3) AS share_of_losses_on_promo_days,
  ROUND(AVG(CASE WHEN is_promo THEN CAST(is_promo AS INT) END) * 0 + AVG(CAST(is_promo AS DOUBLE)), 3) AS share_of_days_on_promo,
  ROUND(1 - AVG(CAST(is_stockout AS DOUBLE)), 4) AS osa_12m
FROM juandiego_dev.harvest_lane.gold_store_sku_daily WHERE date > '2025-11-30';
SELECT category, ROUND(100 * (1 - SUM(stockout_days) / SUM(store_sku_days)), 1) AS osa_pct, ROUND(SUM(est_lost_sales_usd)) AS est_lost_sales_12m_usd
FROM juandiego_dev.harvest_lane.gold_osa_kpis_daily WHERE date > '2025-11-30' GROUP BY category ORDER BY est_lost_sales_12m_usd DESC;
SELECT risk_tier, COUNT(*) AS store_skus, ROUND(SUM(sales_at_risk_usd)) AS sales_at_risk_next_7d_usd
FROM juandiego_dev.harvest_lane.gold_stockout_risk_scores WHERE score_date = '2026-11-30' GROUP BY risk_tier ORDER BY 1
