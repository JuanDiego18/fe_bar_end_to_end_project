# App write-back evidence (Lakebase)

A replenishment manager opened the Replenishment Copilot, selected the top-priority risk, ran the live what-if against the model serving endpoint and approved the order. The app wrote the decision to Lakebase (Postgres table `app.order_decisions`, owned by the app's service principal), which Unity Catalog exposes as `harvest_lane_ops.app.order_decisions`.

```
 decision | store_id |  sku  | recommended_order_units | final_order_units |    ai_action     | risk_before | whatif_risk_after_order |               decided_by               |          decided_at           
----------+----------+-------+-------------------------+-------------------+------------------+-------------+-------------------------+----------------------------------------+-------------------------------
 APPROVED | S033     | P0171 |                     408 |               408 | EXPEDITE_OPEN_PO |       0.977 |                   0.945 | juandiego.vargasrosales@databricks.com | 2026-12-03 00:56:56.155004+00
(1 row)

```

Read back through Unity Catalog (SQL warehouse):

| decision | store_id | sku | final_order_units | ai_action | decided_at |
|---|---|---|---|---|---|
| APPROVED | S033 | P0171 | 408 | EXPEDITE_OPEN_PO | 2026-12-03T00:56:56.155Z |
