# Platform cost (measured, Databricks list prices)

Source: `system.billing.usage` joined to `system.billing.list_prices` (query: `11_platform_cost.sql`). Azure Premium list prices, no discounts. Synthetic data at the scenario's real volume (300 SKUs × 40 stores, 8.76M-row gold fact).

| Component | How it's billed | Measured | Per month |
|---|---|---|---|
| Databricks App (always on) | 0.5 DBU/hour, 24/7 | $12.00/day (idle days Dec 4–5) | ≈ $360 |
| Lakebase (CU_1, always on) | serverless database | $4.52/day (idle days Dec 4–5) | ≈ $135 |
| Daily job (governance → pipeline → scoring + AI → Lakebase sync) | serverless jobs + Claude Haiku | ≈ $2.15/run: Claude $1.13, job tasks $0.53, pipeline ≈ $0.45, sync ≈ $0.05 | ≈ $65 |
| SQL warehouse (Genie and app queries) | serverless, stops when idle | $5–7 on an active day | ≈ $100–150 with daily business use |
| Model Serving endpoint (live what-if) | scales to zero | $0.21 for a day of what-ifs | ≈ $5–10 |
| Weekly retraining | serverless job | $0.20/run | ≈ $1 |
| **Total** | | | **≈ $700/month (≈ $8K/year)** |

- About 1% of the ≈ $0.75M/year in recovered sales (≈ 90× return at list price).
- About 70% of the cost is the always-on app and database; the daily data + AI run is ≈ $2. Scaling to the full assortment grows the daily-run share, not the always-on share.
- The pipeline's Dec 7 cost ($1.31) covers three updates (first run, full refresh, daily incremental); one third is used per daily run. Genie usage is billed as a free-usage SKU and not included. Storage (a few GB) is negligible.

## Query results

| workspace_id | usage_date | product | dbus | list_usd |
|---|---|---|---|---|
| 7405607238738283 | 2026-12-06 | ALL_PURPOSE | 0.21 | 0.12 |
| 7405607238738283 | 2026-12-06 | JOBS | 0.17 | 0.08 |
| 7405607238738283 | 2026-12-07 | APPS | 9.85 | 9.85 |
| 7405607238738283 | 2026-12-07 | SQL | 12.12 | 8.48 |
| 7405607238738283 | 2026-12-07 | LAKEBASE | 17.03 | 5.05 |
| 7405607238738283 | 2026-12-07 | MODEL_SERVING | 26.12 | 2.62 |
| 7405607238738283 | 2026-12-07 | DLT | 2.78 | 1.31 |
| 7405607238738283 | 2026-12-07 | JOBS | 2.61 | 1.23 |
| 7405607238738283 | 2026-12-07 | PREDICTIVE_OPTIMIZATION | 0.41 | 0.19 |
| 7405607238738283 | 2026-12-07 | GENIE | 9.64 | 0.07 |
| 7405607238738283 | 2026-12-07 | NETWORKING | 0.05 | 0.00 |
| 7405607238738283 | 2026-12-08 | APPS | 5.00 | 5.00 |
| 7405607238738283 | 2026-12-08 | LAKEBASE | 8.47 | 2.50 |
| 7405607238738283 | 2026-12-08 | MODEL_SERVING | 0.85 | 0.07 |
| 7405607318188866 | 2026-12-02 | SQL | 7.73 | 5.41 |
| 7405607318188866 | 2026-12-02 | MODEL_SERVING | 20.78 | 2.18 |
| 7405607318188866 | 2026-12-02 | JOBS | 3.86 | 1.81 |
| 7405607318188866 | 2026-12-02 | DLT | 0.82 | 0.38 |
| 7405607318188866 | 2026-12-02 | LAKEBASE | 0.57 | 0.17 |
| 7405607318188866 | 2026-12-02 | PREDICTIVE_OPTIMIZATION | 0.17 | 0.08 |
| 7405607318188866 | 2026-12-03 | APPS | 11.91 | 11.91 |
| 7405607318188866 | 2026-12-03 | SQL | 10.28 | 7.19 |
| 7405607318188866 | 2026-12-03 | LAKEBASE | 20.53 | 6.08 |
| 7405607318188866 | 2026-12-03 | MODEL_SERVING | 39.16 | 3.93 |
| 7405607318188866 | 2026-12-03 | JOBS | 3.95 | 1.86 |
| 7405607318188866 | 2026-12-03 | DLT | 0.67 | 0.31 |
| 7405607318188866 | 2026-12-03 | PREDICTIVE_OPTIMIZATION | 0.21 | 0.10 |
| 7405607318188866 | 2026-12-03 | GENIE | 5.24 |  |
| 7405607318188866 | 2026-12-04 | APPS | 12.00 | 12.00 |
| 7405607318188866 | 2026-12-04 | LAKEBASE | 15.36 | 4.52 |
| 7405607318188866 | 2026-12-04 | PREDICTIVE_OPTIMIZATION | 0.19 | 0.09 |
| 7405607318188866 | 2026-12-05 | APPS | 12.00 | 12.00 |
| 7405607318188866 | 2026-12-05 | LAKEBASE | 15.36 | 4.52 |
| 7405607318188866 | 2026-12-06 | APPS | 0.56 | 0.56 |
| 7405607318188866 | 2026-12-06 | LAKEBASE | 0.83 | 0.24 |
| 7405607318188866 | 2026-12-06 | PREDICTIVE_OPTIMIZATION | 0.18 | 0.08 |
| product | component | dbus | list_usd |
|---|---|---|---|
| MODEL_SERVING | databricks-claude-haiku-4-5 | 10.78 | 1.13 |
| JOBS | job tasks | 1.12 | 0.53 |
