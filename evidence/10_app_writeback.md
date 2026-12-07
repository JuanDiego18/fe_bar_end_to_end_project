# App write-back evidence (Lakebase)

A replenishment manager opened the Replenishment Copilot, selected the top-priority risk and approved the order. The app wrote the decision to Lakebase (Postgres table `app.order_decisions`, owned by the app's service principal), which Unity Catalog exposes as `harvest_lane_ops.app.order_decisions`. (The what-if was not run before this approval, so `whatif_risk_after_order` is empty; live what-if calls are in `08_whatif_serving_endpoint.md`.)

```
 decision | store_id |  sku  | recommended_order_units | final_order_units |    ai_action     | risk_before | whatif_risk_after_order |               decided_by               |          decided_at           
----------+----------+-------+-------------------------+-------------------+------------------+-------------+-------------------------+----------------------------------------+-------------------------------
 APPROVED | S033     | P0171 |                     408 |               408 | EXPEDITE_OPEN_PO |       0.979 |                         | juandiego.vargasrosales@databricks.com | 2026-12-07 04:27:54.252946+00
(1 row)

```

Read back through Unity Catalog (SQL warehouse):

| decision | store_id | sku | final_order_units | ai_action | decided_at |
|---|---|---|---|---|---|
| APPROVED | S033 | P0171 | 408 | EXPEDITE_OPEN_PO | 2026-12-07T04:27:54.252Z |
