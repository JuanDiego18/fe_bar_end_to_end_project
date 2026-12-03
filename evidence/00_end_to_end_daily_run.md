# End-to-end daily run (one Lakeflow Job, all stages)

- Job run: https://adb-7405607318188866.6.azuredatabricks.net/?o=7405607318188866#job/321688797384608/run/32906949700775
- Result: **SUCCESS**

| Order | Task | What it does | Result | Duration |
|---|---|---|---|---|
| 1 | `setup_governance` | Unity Catalog entitlements, row filter, column mask | SUCCESS | 32 s |
| 2 | `lakeflow_pipeline` | Lakeflow declarative pipeline: bronze -> silver -> gold (incremental refresh) | SUCCESS | 172 s |
| 3 | `score_and_recommend` | ML scoring with @champion + order sizing + ai_query explanations | SUCCESS | 166 s |
| 4 | `refresh_lakebase_sync` | Delta -> Lakebase Postgres synced table for the app | SUCCESS | 57 s |
