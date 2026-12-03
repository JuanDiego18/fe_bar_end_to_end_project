# Run evidence: d6216a35-aec3-451d-8747-734127314720
- Job run: https://adb-7405607318188866.6.azuredatabricks.net/?o=7405607318188866#job/321688797384608/run/1009326701578187
- Result: SUCCESS · started 1796259881830 (epoch ms) · duration 166 s
- Exported from the actual job run (code and outputs as text).

# 04 · Score today's stockout risk and generate replenishment recommendations
1. **ML:** score every store × SKU for the latest day with the `@champion` model from Unity Catalog.
2. **Recommended order:** expected demand over *lead time + 7 days* (using the promo lift learned
   from history when a promotion is coming) minus on-hand and open purchase orders, rounded up to the case pack.
3. **Priority:** risk × sales dollars at stake, so the team works the most valuable risks first.
4. **GenAI:** `ai_query` writes a short, plain-language action and rationale for the top risks, for the replenishment manager.

Outputs: `gold_stockout_risk_scores` (all store-SKUs, appended per score date) and
`gold_replenishment_recommendations` (today's prioritized actions → synced to Lakebase for the app).

## Cell 2
```python
dbutils.widgets.text("catalog", "juandiego_dev")
dbutils.widgets.text("schema", "harvest_lane")
dbutils.widgets.text("llm_endpoint", "databricks-claude-haiku-4-5")
dbutils.widgets.text("max_ai_recommendations", "300")
CATALOG, SCHEMA = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")
LLM, MAX_AI = dbutils.widgets.get("llm_endpoint"), int(dbutils.widgets.get("max_ai_recommendations"))
FQ = f"{CATALOG}.{SCHEMA}"
MODEL_NAME = f"{FQ}.stockout_risk_model"

import mlflow, numpy as np, pandas as pd
from mlflow import MlflowClient
mlflow.set_registry_uri("databricks-uc")
mv = MlflowClient().get_model_version_by_alias(MODEL_NAME, "champion")
model = mlflow.pyfunc.load_model(f"models:/{MODEL_NAME}@champion")
score_date = spark.sql(f"SELECT MAX(date) FROM {FQ}.gold_stockout_features").first()[0]
print(f"scoring {score_date} with {MODEL_NAME} v{mv.version}")
```
Output:
```
scoring 2026-11-30 with juandiego_dev.harvest_lane.stockout_risk_model v2
```

## Cell 3
```python
feat = spark.sql(f"""
  SELECT f.*, p.product_name, s.store_name, d.baseline_daily_units,
         COALESCE(l.promo_lift, 1.0) AS upcoming_promo_lift
  FROM {FQ}.gold_stockout_features f
  JOIN {FQ}.dim_product p USING (sku)
  JOIN {FQ}.dim_store s USING (store_id)
  JOIN {FQ}.gold_store_sku_daily d USING (date, store_id, sku)
  LEFT JOIN {FQ}.gold_promo_lift l ON l.category = f.category AND l.promo_discount = f.promo_next_7d_discount
  WHERE f.date = '{score_date}'
""").toPandas()
feat["stockout_risk"] = model.predict(feat)["stockout_risk"].values

rate = feat.baseline_daily_units.fillna(feat.avg_units_28d).fillna(0)
promo_days = np.clip(7 - feat.days_to_next_promo.clip(upper=8) + 1, 0, 7)       # promo days inside the next week
demand_7d = rate * (7 + promo_days * (feat.upcoming_promo_lift - 1))
horizon_demand = demand_7d + rate * feat.contracted_lead_time_days
need = horizon_demand * 1.15 - feat.on_hand_units.fillna(0) - feat.open_po_units_due_7d
feat["expected_demand_7d"] = demand_7d.round(1)
feat["recommended_order_units"] = (np.ceil(need.clip(lower=0) / feat.case_pack) * feat.case_pack).astype(int)
short_units = (demand_7d - feat.on_hand_units.fillna(0) - feat.open_po_units_due_7d).clip(lower=0)
feat["sales_at_risk_usd"] = (short_units * feat.unit_price).round(2)
feat["priority_score"] = (feat.stockout_risk * feat.sales_at_risk_usd).round(2)
feat["risk_tier"] = np.select([feat.stockout_risk >= 0.6, feat.stockout_risk >= 0.3], ["High", "Medium"], "Low")
feat["model_version"] = int(mv.version)
feat["score_date"] = score_date

MODEL_FEATURES = ["on_hand_units", "avg_units_7d", "avg_units_28d", "days_of_supply", "sales_trend_7v28",
    "stockout_days_28d", "is_stockout_today", "is_promo_today", "promo_discount_today", "promo_next_7d_discount",
    "days_to_next_promo", "open_po_units_due_7d", "coverage_ratio_7d", "supplier_on_time_rate_90d",
    "supplier_fill_rate_90d", "contracted_lead_time_days", "shelf_life_days", "case_pack", "unit_price",
    "size_factor", "day_of_week", "category", "store_format", "region"]
keep = ["score_date", "store_id", "store_name", "sku", "product_name", "supplier_id", "stockout_risk", "risk_tier",
        "expected_demand_7d", "recommended_order_units", "sales_at_risk_usd", "priority_score", "model_version"] + MODEL_FEATURES
scores = spark.createDataFrame(feat[list(dict.fromkeys(keep))])
(scores.write.mode("overwrite").option("replaceWhere", f"score_date = '{score_date}'")
       .option("mergeSchema", "true").saveAsTable(f"{FQ}.gold_stockout_risk_scores"))
print(feat.risk_tier.value_counts().to_dict(), f"sales at risk (High): ${feat.loc[feat.risk_tier=='High','sales_at_risk_usd'].sum():,.0f}")
```
Output:
```
{'Low': 8607, 'Medium': 2353, 'High': 1040} sales at risk (High): $45,652
```

## Cell 4
```python
# GenAI explainer: top risks by priority get a concise action + rationale for the replenishment manager.
spark.sql(f"""
CREATE OR REPLACE TABLE {FQ}.gold_replenishment_recommendations
COMMENT 'Today''s prioritized stockout risks with recommended order and an AI-written action/rationale. Synced to Lakebase for the Replenishment app.'
AS WITH top AS (
  SELECT * FROM {FQ}.gold_stockout_risk_scores
  WHERE score_date = '{score_date}' AND risk_tier IN ('High', 'Medium')
  ORDER BY priority_score DESC LIMIT {MAX_AI}
), ai AS (
  SELECT *, ai_query('{LLM}',
    CONCAT(
      'You are a grocery replenishment analyst at Harvest Lane Markets. Write for a store replenishment manager. ',
      'Recommend ONE action from: ORDER_NOW, EXPEDITE_OPEN_PO, TRANSFER_FROM_NEARBY_STORE, MONITOR. Decision rules: ',
      '(1) ORDER_NOW when on-hand plus open orders will not cover expected demand over the next 7 days. ',
      '(2) EXPEDITE_OPEN_PO when an open order exists but arrives too late or the supplier on-time rate is below 85%. ',
      '(3) TRANSFER_FROM_NEARBY_STORE only when the shortfall must be covered within 1-2 days, shorter than the supplier lead time. ',
      '(4) MONITOR only when stockout risk is below 40% and coverage looks adequate. ',
      'A promotion starting soon increases demand sharply. Give a rationale of at most 2 short sentences that cites the numbers below. ',
      'Do not invent facts.\\n',
      'Store: ', store_name, ' (', region, ')\\nProduct: ', product_name, ' [', category, ']\\n',
      'Stockout risk next 7 days: ', CAST(ROUND(stockout_risk * 100) AS INT), '%\\n',
      'On hand: ', COALESCE(CAST(on_hand_units AS STRING), 'unknown (missing snapshot)'), ' units; selling ',
      CAST(ROUND(avg_units_7d, 1) AS STRING), ' units/day; days of supply: ', COALESCE(CAST(ROUND(days_of_supply, 1) AS STRING), 'n/a'), '\\n',
      'Open purchase orders due within 7 days: ', CAST(open_po_units_due_7d AS STRING), ' units; supplier on-time rate (90d): ',
      CAST(ROUND(supplier_on_time_rate_90d * 100) AS INT), '%; lead time ', CAST(contracted_lead_time_days AS STRING), ' days\\n',
      CASE WHEN promo_next_7d_discount > 0 THEN CONCAT('Promotion starting in ', CAST(days_to_next_promo AS STRING), ' day(s) at ',
        CAST(ROUND(promo_next_7d_discount * 100) AS INT), '% off\\n') ELSE 'No promotion in the next 7 days\\n' END,
      'Expected demand next 7 days: ', CAST(expected_demand_7d AS STRING), ' units; recommended order: ',
      CAST(recommended_order_units AS STRING), ' units (case pack ', CAST(case_pack AS STRING), '); sales at risk: $',
      CAST(ROUND(sales_at_risk_usd) AS INT)),
    -- ai_query needs one top-level field here, but returns only the inner object (action, rationale)
    responseFormat => 'STRUCT<recommendation:STRUCT<action:STRING, rationale:STRING>>'
  ) AS ai_raw
  FROM top
)
SELECT * EXCEPT (ai_raw, stockout_risk), ROUND(stockout_risk, 4) AS stockout_risk,
  -- guardrail: anything outside the allowed action list is routed to human review
  CASE WHEN from_json(ai_raw, 'action STRING, rationale STRING').action
            IN ('ORDER_NOW', 'EXPEDITE_OPEN_PO', 'TRANSFER_FROM_NEARBY_STORE', 'MONITOR')
       THEN from_json(ai_raw, 'action STRING, rationale STRING').action ELSE 'REVIEW' END AS ai_action,
  from_json(ai_raw, 'action STRING, rationale STRING').rationale AS ai_rationale,
  '{LLM}' AS ai_model, current_timestamp() AS generated_at,
  CONCAT(store_id, '|', sku, '|', CAST(score_date AS STRING)) AS recommendation_id
FROM ai
""")
spark.sql(f"ALTER TABLE {FQ}.gold_replenishment_recommendations SET TBLPROPERTIES (delta.enableChangeDataFeed = true)")
out = spark.sql(f"SELECT ai_action, COUNT(*) n, ROUND(SUM(sales_at_risk_usd)) usd FROM {FQ}.gold_replenishment_recommendations GROUP BY 1 ORDER BY 2 DESC").toPandas()
print(out.to_string(index=False))
display(spark.sql(f"SELECT store_name, product_name, stockout_risk, recommended_order_units, ai_action, ai_rationale FROM {FQ}.gold_replenishment_recommendations ORDER BY priority_score DESC LIMIT 5"))
dbutils.notebook.exit(f"score_date={score_date};rows={len(feat)};ai_rows={int(out.n.sum())}")
```
Output:
```
score_date=2026-11-30;rows=12000;ai_rows=300
```
