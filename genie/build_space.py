"""Builds the Genie space definition (genie/space.json) for Harvest Lane Markets and creates/updates it.
Run: python3 genie/build_space.py [--create | --update SPACE_ID]"""
import json, subprocess, sys
sys.path.insert(0, __import__("os").path.expanduser("~/.vibe/marketplace/plugins/fe-internal-tools/skills/genie-rooms/resources"))
from genie_space_builder import GenieSpaceBuilder  # authoring helper (not committed); output JSON is committed

FQ, WH, PROFILE = "juandiego_dev.harvest_lane", "cc5380243622ecdf", "fe-bar-2"
space = GenieSpaceBuilder(
    title="Harvest Lane · Stockouts & On-Shelf Availability",
    description="Ask about stockouts, on-shelf availability (OSA), estimated lost sales, promotions, supplier reliability "
                "and today's AI replenishment recommendations for Harvest Lane Markets (40 stores, top 300 SKUs). Synthetic data.",
    warehouse_id=WH)
space.set_instructions(
    "Business definitions for Harvest Lane Markets:\n"
    "- A stockout day is a store x SKU day whose end-of-day on-hand units are 0 (is_stockout = true).\n"
    "- On-shelf availability (OSA) = 1 - stockout_days / store_sku_days. Always show OSA as a percentage with one decimal.\n"
    "- Lost sales are ESTIMATED (est_lost_sales_usd): demand is not observed when the shelf is empty. Say 'estimated' when reporting them.\n"
    "- 'Today', 'this week' and 'last month' are relative to the latest date in the data (MAX(date) of gold_store_sku_daily, currently 2026-11-30), not the calendar.\n"
    "- For KPI questions by region/category/date use gold_osa_kpis_daily (pre-aggregated). Use gold_store_sku_daily only for store- or SKU-level detail.\n"
    "- Today's risks and recommended actions live in gold_replenishment_recommendations (one row per store x SKU at risk; ai_action is the AI-recommended action). "
    "gold_stockout_risk_scores has every store x SKU scored per score_date.\n"
    "- Join store and product names from dim_store and dim_product. Supplier reliability is in gold_supplier_performance_daily (trailing 90 days, per date).\n"
    "- Users only see the regions they are entitled to (row-level security), so totals may cover a subset of regions.\n"
    "- Manager decisions on recommendations (APPROVED / ADJUSTED / REJECTED, final order units) are written by the Replenishment app to Lakebase "
    "and readable as harvest_lane_ops.app.order_decisions. Join to gold_replenishment_recommendations on recommendation_id.")
for t in ["gold_osa_kpis_daily", "gold_store_sku_daily", "gold_replenishment_recommendations", "gold_stockout_risk_scores",
          "gold_supplier_performance_daily", "dim_store", "dim_product", "dim_supplier"]:
    space.add_table(f"{FQ}.{t}")
# On a fresh deploy the app creates this Lakebase table on first use: run with HL_BOOTSTRAP=1 first, then --update without it.
BOOTSTRAP = __import__("os").environ.get("HL_BOOTSTRAP") == "1"
if not BOOTSTRAP:
    space.add_table("harvest_lane_ops.app.order_decisions")
if not BOOTSTRAP: space.add_example_sql(title="How are managers acting on today's AI recommendations?", sql=f"""
SELECT r.ai_action, COUNT(r.recommendation_id) AS recommendations, COUNT(d.decision_id) AS decided,
  COUNT_IF(d.decision = 'APPROVED') AS approved, COUNT_IF(d.decision = 'ADJUSTED') AS adjusted, COUNT_IF(d.decision = 'REJECTED') AS rejected
FROM {FQ}.gold_replenishment_recommendations r
LEFT JOIN harvest_lane_ops.app.order_decisions d ON d.recommendation_id = r.recommendation_id
GROUP BY r.ai_action ORDER BY recommendations DESC""".strip())
space.add_example_sql(title="Which 10 stores had the most estimated lost sales from stockouts last month?", sql=f"""
SELECT s.store_name, s.region, ROUND(SUM(d.est_lost_sales_usd)) AS est_lost_sales_usd, SUM(CAST(d.is_stockout AS INT)) AS stockout_days
FROM {FQ}.gold_store_sku_daily d JOIN {FQ}.dim_store s USING (store_id)
WHERE d.date >= trunc(add_months((SELECT MAX(date) FROM {FQ}.gold_store_sku_daily), -1), 'MM')
  AND d.date < trunc((SELECT MAX(date) FROM {FQ}.gold_store_sku_daily), 'MM')
GROUP BY ALL ORDER BY est_lost_sales_usd DESC LIMIT 10""".strip())
space.add_example_sql(title="What was on-shelf availability by category in November 2026?", sql=f"""
SELECT category, ROUND(100 * (1 - SUM(stockout_days) / SUM(store_sku_days)), 1) AS osa_pct,
  ROUND(SUM(est_lost_sales_usd)) AS est_lost_sales_usd
FROM {FQ}.gold_osa_kpis_daily WHERE date BETWEEN '2026-11-01' AND '2026-11-30'
GROUP BY category ORDER BY osa_pct""".strip())
space.add_example_sql(title="How much worse is availability during promotions?", sql=f"""
SELECT CASE WHEN is_promo THEN 'On promotion' ELSE 'Regular price' END AS price_state,
  ROUND(100 * AVG(CAST(is_stockout AS DOUBLE)), 1) AS stockout_rate_pct, ROUND(SUM(est_lost_sales_usd)) AS est_lost_sales_usd
FROM {FQ}.gold_store_sku_daily GROUP BY ALL""".strip())
space.add_example_sql(title="What are today's highest-priority stockout risks and the recommended actions?", sql=f"""
SELECT store_name, product_name, ROUND(100 * stockout_risk) AS risk_pct, recommended_order_units, ai_action,
  ROUND(sales_at_risk_usd) AS sales_at_risk_usd, ai_rationale
FROM {FQ}.gold_replenishment_recommendations ORDER BY priority_score DESC LIMIT 20""".strip())
space.add_example_sql(title="Which suppliers have the worst on-time rate in the last 90 days?", sql=f"""
SELECT v.supplier_name, ROUND(100 * p.on_time_rate_90d, 1) AS on_time_pct, ROUND(100 * p.fill_rate_90d, 1) AS fill_rate_pct, p.deliveries_90d
FROM {FQ}.gold_supplier_performance_daily p JOIN {FQ}.dim_supplier v USING (supplier_id)
WHERE p.date = (SELECT MAX(date) FROM {FQ}.gold_supplier_performance_daily) ORDER BY on_time_pct""".strip())
space.validate()
d = space.to_dict()
qs = ["Which 10 stores had the most estimated lost sales from stockouts last month?",
      "What was on-shelf availability by category in November 2026?",
      "How much worse is availability during promotions?",
      "What are today's highest-priority stockout risks and the recommended actions?",
      "Which suppliers have the worst on-time rate in the last 90 days?",
      "How are managers acting on today's AI recommendations?"]
d["config"] = {"sample_questions": sorted([{"id": f"{i:032x}", "question": [q]} for i, q in enumerate(qs, 1)], key=lambda x: x["id"])}
open(__import__("os").path.join(__import__("os").path.dirname(__file__), "space.json"), "w").write(json.dumps(d, indent=1))
print("tables:", [t["identifier"] for t in d["data_sources"]["tables"]])

if len(sys.argv) > 1:
    body = json.dumps({"warehouse_id": WH, "title": space.title, "description": space.description,
                       "serialized_space": json.dumps(d)})
    if sys.argv[1] == "--create":
        out = subprocess.run(["databricks", "api", "post", "/api/2.0/genie/spaces", "-p", PROFILE, "--json", body], capture_output=True, text=True)
    else:
        out = subprocess.run(["databricks", "api", "patch", f"/api/2.0/genie/spaces/{sys.argv[2]}", "-p", PROFILE, "--json", body], capture_output=True, text=True)
    print(out.stdout[:800], out.stderr[:800])
