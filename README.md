# Harvest Lane Markets · Stop stockouts before they hit the shelf

**Industry:** Retail · Grocery  **Buyer:** VP Supply Chain (executive sponsor) and Replenishment Manager (domain owner)
**Built on Databricks:** Lakeflow → Unity Catalog → ML + GenAI → Lakebase → Genie → Databricks App, deployed as one Asset Bundle.

> All data is synthetic. Harvest Lane Markets is a fictional 40-store regional grocery chain; this build covers its top 300 SKUs.

---

## 1. The business problem

Harvest Lane's shelves are empty on **5% of store × SKU days** (on-shelf availability, OSA, of **95.0%**), and it gets much worse exactly when the chain spends money to drive traffic: during promotions, stockouts jump to **16%**.

Over the last 12 months that cost an estimated **$3.65M in lost sales** on these 300 SKUs (3.0% of demand). **Promotion days are only 7% of days but 27.5% of the losses.** Fresh categories are hit hardest: Meat & Seafood runs at 89.9% OSA, Bakery 90.9%, Fresh Produce 92.7%.

Why it happens (and what the data shows):
- Stores reorder by a "last 14 days average" rule that **ignores upcoming promotions** and **under-forecasts after a stockout**, because POS only records what sold, not what customers wanted.
- **14% of deliveries arrive late** and 5% are short-shipped, and nobody sees the risk until the shelf is already empty.
- Replenishment managers have no prioritized view: today they work from "lowest days of supply", which is right only **56%** of the time.

## 2. The outcome

The **Replenishment Copilot** tells each manager every morning which store × SKU will run out in the next 7 days, how much is at stake, what to do (order, expedite, transfer) and why, and lets them act in one click.

| KPI (buyer's language) | Today | With the Copilot | How it is measured |
|---|---|---|---|
| **Recovered sales** | n/a | **≈ $0.75M / year** (≈ $0.24M gross profit at 32.5% margin) | $3.65M annual loss × 34.1% of dollars-at-stake caught × 60% prevented |
| **On-shelf availability** | 95.0% | **≈ 95.9%** | 30.8% of upcoming stockouts caught × 60% prevented → 18.5% fewer stockout days |
| **Alert precision** (manager time) | 56% (rule of thumb) | **73%** | Share of daily alerts that really stock out within 7 days |
| **Wasted alert reviews** | 436 per 1,000 | **268 per 1,000** (−38%) | 1 − precision |
| **Incremental vs. a rule-based alert list** | | **+$0.19M / year** | 34.1% vs 25.5% of dollars at stake caught, same team capacity |

**Assumptions (mine, conservative):** the team reviews **1,000 alerts per day chain-wide** (≈ 25 per store) and **60%** of the stockouts it catches are actually prevented. The lost-sales base is itself conservative: the estimate recovers **86% of the true lost demand** in the simulation (`evidence/02_pipeline_checks_results.md`). The capture rates come from a held-out test period (Sep–Nov 2026) the model never saw. These figures cover 300 SKUs in 40 stores; the same method applies to the full assortment.

## 3. What the manager does with it (the demo)

1. Opens **Today's risks**: the 300 store-SKUs with the most sales at stake (out of 1,037 high-risk across the chain); the High tier alone is 213 store-SKUs and $38.3K of sales at risk in the next 7 days, 84% of them driven by a promotion starting this week.
2. Clicks the top item, *Fresh Produce item 0171 at store #33*. Stockout risk 98%; Claude explains: *"With a 98% stockout risk and only 1.7 days of supply on hand, the 120-unit open PO is critical, but the supplier's 80% on-time rate falls below the 85% threshold and the 4-day lead time will not arrive before the promotion drives demand to 384.3 units over 7 days. Expediting this order is essential…"*
3. Runs a **what-if** against the live model: ordering the recommended 408 units only moves risk 98% → 96%, because the shelf empties before any new order arrives. That is why the AI says *expedite*, not just *order*.
4. Approves. The decision is written to **Lakebase** in milliseconds and is immediately queryable in Unity Catalog.
5. The VP asks **Genie**: *"Which 10 stores had the most estimated lost sales last month?"* and *"How are managers acting on today's AI recommendations?"* and gets governed answers with the SQL shown.

## 4. The integrated data journey

```mermaid
flowchart LR
  A[Raw feeds in UC Volume<br/>POS CSV · inventory JSON · deliveries CSV<br/>promotions · master data] -->|Auto Loader| B[Lakeflow pipeline<br/>bronze → silver → gold<br/>expectations, dedupe, dense daily fact]
  B --> C[Unity Catalog<br/>row filter by region · unit-cost mask<br/>tags · comments · lineage]
  C --> D[ML: 7-day stockout model<br/>MLflow · UC registry @champion<br/>Model Serving endpoint]
  D --> E[GenAI: ai_query + Claude<br/>action + rationale per risk]
  E --> F[Lakebase Postgres<br/>synced recommendations<br/>+ app write-back of decisions]
  F --> G[Databricks App<br/>Replenishment Copilot]
  D -. live what-if .-> G
  C --> H[Genie space<br/>governed natural-language Q&A]
  H --> G
  F -->|harvest_lane_ops catalog| H
```

Everything runs as **one daily Lakeflow Job**: `setup_governance → lakeflow_pipeline → score_and_recommend → refresh_lakebase_sync` (plus a weekly training job). Each step consumes the previous step's governed output; nothing is a standalone demo.

| Stage | What I built | Key result (text evidence) |
|---|---|---|
| **Raw data** | Simulator of 2 years of store operations with the real mechanics of grocery stockouts, plus realistic data defects (POS omits zero-sale rows, re-sent duplicates, inventory outages, negative counts, in-transit POs) | 12,000 store-SKUs × 730 days; 5.0% stockouts, 16.1% on promo days · `evidence/01_generate_raw_data_run.md` |
| **Lakeflow** | Declarative pipeline (SQL): Auto Loader bronze, silver with expectations, gold dense daily fact, learned promo lift, lost-sales estimate, supplier reliability, open POs, model features | 12,795 duplicates removed, 6,963 negative counts dropped, 8.76M-row dense fact, lost-sales estimate = 86% of truth · `evidence/02_*` |
| **Unity Catalog** | Entitlements-as-data (`access_region_map`), region **row filter** and **unit-cost mask** declared in the pipeline DDL, tags, comments, least-privilege grants for the app | Regional manager sees only North's 1,500 store-SKUs; cost masked · `evidence/03_*` |
| **ML** | Gradient-boosted classifier with **business-logic monotonic constraints**, time-based split, MLflow tracking, UC registry `@champion`, Model Serving | AUC 0.840; at 1,000 alerts/day catches 34.1% of dollars at stake vs 25.5% for the rule of thumb · `evidence/04b_*` |
| **GenAI** | `ai_query` (Claude Haiku 4.5) grounded with replenishment decision rules, structured output, allowed-action guardrail | 300 recommendations, 0 missing, every action valid · `evidence/05_*`, `06_*` |
| **Lakebase** | Postgres instance, UC database catalog, snapshot synced table, app-owned `order_decisions` table | 300 rows synced; manager decision written and read back through UC · `evidence/10_*` |
| **Genie** | Space over the gold tables and the Lakebase decisions table, with business definitions and example SQL (`genie/space.json`) | Answers to 5 business questions with SQL · `evidence/07_*` |
| **Databricks App** | Streamlit Replenishment Copilot: risks from Lakebase, AI rationale, live what-if via Model Serving, Approve/Adjust/Reject write-back, Genie chat | What-if lowers risk in 300/300 cases; endpoint = batch score in 300/300 · `evidence/08_*` |

## 5. Decisions and trade-offs

| Decision | Why | Trade-off I accepted |
|---|---|---|
| **Predict "stockout in the next 7 days"** rather than forecast demand | It is the decision the manager makes, and it ranks work directly by urgency | A demand forecast would also size orders; I size orders with a transparent rule (expected demand over lead time + 7 days × 1.15 − on hand − on order, rounded to the case pack) |
| **Time-based split** (train to Aug 2026, test Sep–Nov) | A random split leaks the future through rolling features and overstates accuracy | Slightly lower reported metrics, but honest ones |
| **Evaluate at fixed alert capacity** (200/500/1,000 per day) | Managers have limited time; AUC alone does not say if the tool beats today's process | Needed an explicit capacity assumption (1,000/day) |
| **Monotonic constraints (v2 in the first build; registered as v1 after the Dec 6 redeploy to a fresh registry)** | v1 partly learned "an open order means trouble" (stores order when stock is low), so the what-if sometimes showed risk *rising* after ordering. Constraints force more stock on hand or on order to never raise risk, and a deeper upcoming promotion to never lower it | AUC 0.841 → 0.840 (negligible); what-if now lowers risk in 300/300 cases (v1: it failed to lower risk in 29% of cases) |
| **Lost sales are estimated, not observed** (recent in-stock non-promo rate × learned promo lift) | POS cannot see demand on an empty shelf; this is how retailers do it | Conservative: 86% of true lost demand in the simulation, so the business case understates value |
| **Promo lift learned from data** (by category × discount) rather than hard-coded | Keeps the estimate honest and explainable to merchandising | Sparse for rare discount levels (falls back to 1.0) |
| **GenAI explains; ML decides** | The score and order quantity are deterministic and auditable; the LLM only turns them into an action and plain-language rationale, grounded by explicit rules and validated against an allowed list (otherwise `REVIEW`) | The LLM cannot add facts the features don't have (e.g. exact PO ETA; it infers arrival from lead time) |
| **Claude Haiku 4.5 for the batch explainer** | 300 calls a day, short structured output: speed and cost matter more than depth | Sonnet/Opus would write richer rationales at higher cost |
| **Lakebase snapshot sync** (not continuous) | Recommendations change once a day; snapshot is simplest and cheapest | Up to one job-run of latency, acceptable for a daily process |
| **Entitlements as data** (`access_region_map`) for row filter and mask | Access changes become data changes, auditable and reviewable, no code deploys | One more table to govern (it is governed in UC like everything else) |
| **One Asset Bundle** for pipeline, jobs, Lakebase, serving and app | Reproducible, reviewable, promotable to prod | Genie space is created by a script (`genie/build_space.py`) because it is not a bundle resource |

## 6. AI as a teammate

I built this with **Claude Code** as a pair-programmer, working in the Databricks workspace through the CLI and the Asset Bundle. How I used it:

- **Scoping and design**: I chose the industry, the fictional customer, the buyers, the KPIs and the value assumptions; the AI proposed the end-to-end architecture, which I adjusted.
- **Synthetic data with realistic failure modes**: the AI drafted the simulator; I tuned it locally to industry-realistic levels (first pass showed 8.4% lost sales and 41% late deliveries, too pessimistic; tuned to 3.8% and 14%).
- **Test, don't trust**: every layer has a check that runs against real outputs. That caught real bugs the AI introduced:
  - the region row filter's parameter was named `region`, which inside the subquery resolved to the mapping table's own column and let **everything** through; the before/after test exposed it and it is fixed and documented in `src/00_setup_governance.py`;
  - `ai_query` returned the structured output without its wrapper field, so the first run silently produced empty rationales; the quality check caught 300/300 missing and the parser was fixed;
  - the what-if test across all 300 recommendations exposed the non-monotonic v1 model, which led to the v2 constraints.
- **Prompt engineering**: a first prompt let the LLM say "MONITOR" for an item with one day of supply and a promotion tomorrow. I added explicit replenishment decision rules and an allowed-action guardrail.
- **Evidence as text**: the AI wrote small tools (`tools/`) that export each job run's code and outputs to Markdown, run SQL checks and ask Genie through its API, so the evaluator can read what actually ran.

Patterns reused: Lakeflow expectations + dense calendar fact, learned promo lift, capacity-constrained model evaluation, entitlement-table row filters, "ML decides / LLM explains" with structured output and guardrails, Lakebase synced table + app write-back.

## 7. Repository map

```
databricks.yml                     Asset Bundle (dev target)
resources/                         pipeline, jobs, Lakebase, synced table, serving endpoint, app
src/harvest_lane/simulator.py      synthetic store-operations simulator
src/00_setup_governance.py         UC entitlements, row filter, column mask
src/01_generate_raw_data.py        lands raw feeds in the UC Volume
src/pipeline/01_bronze.sql         Lakeflow: Auto Loader ingestion
src/pipeline/02_silver.sql         Lakeflow: cleaned tables + expectations (+ cost mask)
src/pipeline/03_gold.sql           Lakeflow: daily fact, KPIs, lost sales, features (+ row filter)
src/03_train_stockout_model.py     model training, business evaluation, UC registration
src/04_score_and_recommend.py      daily scoring, order sizing, ai_query explainer
src/05_refresh_lakebase_sync.py    refreshes the Lakebase synced table
src/05_app_access_grants.sql       UC grants for the app's service principal
src/06_lakebase_app_grants.sql     Postgres grants for the app's role
app/                               Databricks App (Streamlit)
genie/                             Genie space definition and builder
tools/                             evidence tooling (SQL runner, run exporter, Genie and what-if checks)
evidence/                          committed run outputs, query results and test results (text)
deck/                              business presentation
demo/                              demo script and objection handling for the roleplay
```

## 8. How to run it

```bash
# Fresh workspace: deploy in stages, because each layer needs the previous layer's output.
# 1. Data, pipeline and jobs (include only generate_data.job.yml, pipeline.yml, jobs.yml in databricks.yml)
databricks bundle deploy -p <profile>
databricks bundle run harvest_lane_daily --only setup_governance -p <profile>   # schema, volume, row filter, mask
databricks bundle run harvest_lane_generate_raw_data -p <profile>               # synthetic raw feeds
databricks bundle run harvest_lane_daily --only lakeflow_pipeline -p <profile>
databricks bundle run harvest_lane_train_model -p <profile>                     # registers @champion; set var model_version
databricks bundle run harvest_lane_daily --only score_and_recommend -p <profile>
# 2. Add serving.yml, lakebase.yml, lakebase_sync.yml and deploy (the model and gold table now exist)
databricks bundle deploy -p <profile>
# 3. Genie space without the app's decisions table (it does not exist yet), then set var genie_space_id
HL_BOOTSTRAP=1 python3 genie/build_space.py --create
# 4. Include resources/*.yml, deploy and start the app; apply src/05_* (UC) and src/06_* (Postgres) grants for its service principal
databricks bundle deploy -p <profile> && databricks bundle run replenishment_app -p <profile>
# 5. Approve one decision in the app (creates app.order_decisions), then add it to Genie
python3 genie/build_space.py --update <genie_space_id>
databricks bundle run harvest_lane_daily -p <profile>                           # full daily run end to end
```

## 9. Limitations and next steps

- **Order sizing** is a transparent rule; next step is a probabilistic demand forecast to size orders and safety stock per SKU.
- **PO ETA**: passing each open PO's expected date to the model and the LLM would sharpen "expedite vs. order".
- **Store-to-store transfers** need a nearby-store inventory feature before the AI can recommend them confidently.
- **Closed loop**: approved decisions are captured in Lakebase; the next model version can learn which recommendations managers accept and which actions actually prevented stockouts.
- **Production**: move the bundle to a prod target with a service principal `run_as`, scheduled daily job and model-monitoring on the serving endpoint.
