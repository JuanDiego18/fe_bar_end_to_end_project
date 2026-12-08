-- Platform cost of the build, from the billing system tables at Databricks list prices.
-- Workspaces: 7405607318188866 (original, built Dec 2, idle Dec 4-5) and 7405607238738283 (redeployed Dec 6-7).
WITH u AS (
  SELECT u.*, u.usage_quantity * p.pricing.effective_list.default AS list_usd
  FROM system.billing.usage u
  LEFT JOIN system.billing.list_prices p
    ON u.sku_name = p.sku_name AND u.cloud = p.cloud AND u.usage_unit = p.usage_unit
   AND u.usage_end_time >= p.price_start_time AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
  WHERE u.workspace_id IN ('7405607318188866', '7405607238738283') AND u.usage_date >= '2026-12-02')
SELECT workspace_id, usage_date, billing_origin_product AS product, ROUND(SUM(usage_quantity), 2) AS dbus, ROUND(SUM(list_usd), 2) AS list_usd
FROM u GROUP BY ALL HAVING SUM(usage_quantity) > 0.05 ORDER BY workspace_id, usage_date, list_usd DESC;
-- One complete daily run (job run 90425952308850): job tasks and the ai_query (Claude Haiku) explanations
WITH u AS (
  SELECT u.*, u.usage_quantity * p.pricing.effective_list.default AS list_usd
  FROM system.billing.usage u
  LEFT JOIN system.billing.list_prices p
    ON u.sku_name = p.sku_name AND u.cloud = p.cloud AND u.usage_unit = p.usage_unit
   AND u.usage_end_time >= p.price_start_time AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
  WHERE u.workspace_id = '7405607238738283' AND u.usage_date >= '2026-12-06')
SELECT billing_origin_product AS product, COALESCE(usage_metadata.endpoint_name, 'job tasks') AS component,
  ROUND(SUM(usage_quantity), 2) AS dbus, ROUND(SUM(list_usd), 2) AS list_usd
FROM u WHERE usage_metadata.job_run_id = '90425952308850' GROUP BY ALL ORDER BY list_usd DESC
