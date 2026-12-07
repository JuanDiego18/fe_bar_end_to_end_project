# What-if evidence: live calls to the model serving endpoint (same request the Replenishment app sends)

Endpoint `dev_juandiego_vargasrosales_harvest-lane-stockout-risk`, 300 recommendations read from Lakebase (score date 2026-11-30, model v1).
Endpoint risk equals the batch-scored risk for 300/300 rows (online/offline consistency).

| Situation | n | median risk change after the recommended order | share where risk goes down | share where risk goes up |
|---|---|---|---|---|
| All recommendations | 300 | -14.2 pts | 100% | 0% |
| On-hand lasts until a new order can arrive | 80 | -22.1 pts | 100% | 0% |
| Runs out before a new order can arrive (expedite / transfer) | 220 | -10.9 pts | 100% | 0% |

Top 5 by priority:

| Store | Product | AI action | risk as-is | risk after order |
|---|---|---|---|---|
| Harvest Lane #33 (East) | Fresh Produce item 0171 | EXPEDITE_OPEN_PO | 98% | 96% |
| Harvest Lane #39 (South) | Fresh Produce item 0189 | ORDER_NOW | 70% | 23% |
| Harvest Lane #9 (North) | Fresh Produce item 0171 | EXPEDITE_OPEN_PO | 91% | 85% |
| Harvest Lane #34 (West) | Fresh Produce item 0171 | ORDER_NOW | 99% | 90% |
| Harvest Lane #2 (East) | Fresh Produce item 0171 | EXPEDITE_OPEN_PO | 95% | 84% |