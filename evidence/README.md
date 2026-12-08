# Execution evidence (text)

Everything here was produced by actually running the build on Databricks (job runs exported with their outputs, SQL checks run on the serverless warehouse, live API calls). Read in this order:

| # | File | Proves |
|---|---|---|
| 00 | `00_end_to_end_daily_run.md` | One Lakeflow Job runs every stage end to end: governance → Lakeflow pipeline → ML + GenAI → Lakebase sync (all SUCCESS) |
| 00b | `00b_setup_governance_run.md` | Unity Catalog entitlements table, row-filter and column-mask functions created |
| 01 | `01_generate_raw_data_run.md` | Synthetic raw feeds landed in the UC Volume; stockout rate 5.0% (16.1% on promo days), lost sales 3.85% of revenue |
| 02 | `02_pipeline_checks.sql` / `_results.md` | Row counts bronze → silver → gold, data-quality expectation results, lost-sales estimate vs. simulated truth (86%), learned promo lift |
| 02b | `02b_pipeline_latest_update.sql` / `_results.md` | Every flow of the latest pipeline update COMPLETED, with output row counts |
| 03 | `03_row_filter_test.sql` / `_results.md` | Region row filter and unit-cost mask enforced (before / North-only / restored) |
| 04a | `04a_train_model_v1_run.md` | First model (v1, original workspace, before the Dec 6 redeploy): AUC 0.841, business evaluation vs. the rule of thumb; kept as the history behind the monotonic constraints |
| 04b | `04b_train_model_v2_monotonic_run.md` | Model with monotonic business constraints: AUC 0.840, registered `@champion` (v2 originally; v1 in the redeployed workspace's fresh registry) |
| 05 | `05_score_and_recommend_run.md` | Daily scoring of 12,000 store-SKUs, 300 AI recommendations via `ai_query` |
| 05b | `05b_refresh_lakebase_sync_run.md` | Delta → Lakebase synced table refreshed |
| 06 | `06_ai_recommendations_check.sql` / `_results.md` | AI output quality: actions valid, no missing rationales, sample rationales |
| 07 | `07_genie_questions.md`, `07b_genie_decisions_question.md` | Genie answers business questions via the Conversation API (SQL + results), including manager decisions from Lakebase |
| 08 | `08_whatif_serving_endpoint.md` | Live Model Serving calls: online = batch score in 300/300; ordering lowers risk in 300/300 |
| 09 | `09_business_case.sql` / `_results.md` | 12-month net sales, estimated lost sales, promo share of losses, OSA by category, today's risk tiers |
| 10 | `10_app_writeback.md` | A manager's approval in the Databricks App written to Lakebase and read back through Unity Catalog |
| 11 | `11_platform_cost.sql` / `_results.md` | Measured platform cost from the billing system tables: ≈ $700/month at list price (≈ 1% of the value), by component |
