SELECT ai_action, risk_tier, COUNT(*) AS recommendations, ROUND(SUM(sales_at_risk_usd)) AS sales_at_risk_usd, COUNT_IF(ai_rationale IS NULL) AS missing_rationale
FROM juandiego_dev.harvest_lane.gold_replenishment_recommendations GROUP BY ALL ORDER BY recommendations DESC;
SELECT store_name, product_name, ROUND(stockout_risk, 2) AS risk, on_hand_units AS on_hand, ROUND(days_of_supply, 1) AS dos, open_po_units_due_7d AS open_po,
  promo_next_7d_discount AS promo_ahead, recommended_order_units AS rec_order, ROUND(sales_at_risk_usd) AS usd_at_risk, ai_action, ai_rationale
FROM juandiego_dev.harvest_lane.gold_replenishment_recommendations ORDER BY priority_score DESC LIMIT 8
