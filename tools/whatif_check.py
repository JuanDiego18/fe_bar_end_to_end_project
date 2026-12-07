"""What-if check against the live model serving endpoint, for every recommendation in Lakebase:
risk as-is vs risk after placing the recommended order. Writes evidence/08_whatif_serving_endpoint.md.
Usage: python3 tools/whatif_check.py <recs.json exported from Lakebase>"""
import json, statistics as st, subprocess, sys
ENDPOINT, PROFILE = "dev_juandiego_vargasrosales_harvest-lane-stockout-risk", "fe-bar-2"
F = ["on_hand_units", "avg_units_7d", "avg_units_28d", "days_of_supply", "sales_trend_7v28", "stockout_days_28d",
     "is_stockout_today", "is_promo_today", "promo_discount_today", "promo_next_7d_discount", "days_to_next_promo",
     "open_po_units_due_7d", "coverage_ratio_7d", "supplier_on_time_rate_90d", "supplier_fill_rate_90d",
     "contracted_lead_time_days", "shelf_life_days", "case_pack", "unit_price", "size_factor", "day_of_week",
     "category", "store_format", "region"]
recs = json.loads(open(sys.argv[1]).read().strip())
rows = []
for r in recs:
    b = {f: r[f] for f in F}; a = dict(b)
    a["open_po_units_due_7d"] = (r["open_po_units_due_7d"] or 0) + r["recommended_order_units"]
    a["coverage_ratio_7d"] = ((r["on_hand_units"] or 0) + a["open_po_units_due_7d"]) / (r["avg_units_7d"] * 7) if r["avg_units_7d"] else None
    rows += [b, a]
out = subprocess.run(["databricks", "serving-endpoints", "query", ENDPOINT, "--json", json.dumps({"dataframe_records": rows}),
                      "-p", PROFILE, "-o", "json"], capture_output=True, text=True)
p = [x["stockout_risk"] for x in json.loads(out.stdout)["predictions"]]
d = [(p[2 * i], p[2 * i + 1], recs[i]) for i in range(len(recs))]
batch_match = sum(abs(x[0] - x[2]["stockout_risk"]) < 1e-3 for x in d)
lines = ["# What-if evidence: live calls to the model serving endpoint (same request the Replenishment app sends)", "",
         f"Endpoint `{ENDPOINT}`, {len(recs)} recommendations read from Lakebase (score date {recs[0]['score_date']}, model v{recs[0]['model_version']}).",
         f"Endpoint risk equals the batch-scored risk for {batch_match}/{len(recs)} rows (online/offline consistency).", "",
         "| Situation | n | median risk change after the recommended order | share where risk goes down | share where risk goes up |",
         "|---|---|---|---|---|"]
groups = [("All recommendations", d),
          ("On-hand lasts until a new order can arrive", [x for x in d if (x[2]["days_of_supply"] or 0) >= x[2]["contracted_lead_time_days"]]),
          ("Runs out before a new order can arrive (expedite / transfer)", [x for x in d if (x[2]["days_of_supply"] or 0) < x[2]["contracted_lead_time_days"]])]
for name, g in groups:
    ch = [x[1] - x[0] for x in g]
    lines.append(f"| {name} | {len(g)} | {st.median(ch) * 100:+.1f} pts | {sum(c < -1e-9 for c in ch) / len(ch):.0%} | {sum(c > 1e-9 for c in ch) / len(ch):.0%} |")
top = sorted(d, key=lambda x: -x[2]["priority_score"])[:5]
lines += ["", "Top 5 by priority:", "", "| Store | Product | AI action | risk as-is | risk after order |", "|---|---|---|---|---|"]
lines += [f"| {x[2]['store_name']} | {x[2]['product_name']} | {x[2]['ai_action']} | {x[0]:.0%} | {x[1]:.0%} |" for x in top]
open("evidence/08_whatif_serving_endpoint.md", "w").write("\n".join(lines)); print("\n".join(lines))
