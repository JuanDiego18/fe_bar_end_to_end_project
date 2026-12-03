# Genie evidence: questions asked through the Conversation API (same path the app uses)

## Q: How are managers acting on today's AI recommendations?
Status: COMPLETED

Genie interpretation: You want to see how managers are responding to today's AI-generated replenishment recommendations, broken down by the type of AI action suggested.

```sql
SELECT
  `r`.`ai_action`,
  COUNT(`r`.`recommendation_id`) AS `recommendations`,
  COUNT(`d`.`decision_id`) AS `decided`,
  COUNT_IF(`d`.`decision` = 'APPROVED') AS `approved`,
  COUNT_IF(`d`.`decision` = 'ADJUSTED') AS `adjusted`,
  COUNT_IF(`d`.`decision` = 'REJECTED') AS `rejected`
FROM `juandiego_dev`.`harvest_lane`.`gold_replenishment_recommendations` AS `r`
LEFT JOIN `harvest_lane_ops`.`app`.`order_decisions` AS `d`
  ON `d`.`recommendation_id` = `r`.`recommendation_id`
WHERE `r`.`score_date` = (
  SELECT MAX(`score_date`)
  FROM `juandiego_dev`.`harvest_lane`.`gold_replenishment_recommendations`
)
  AND `r`.`ai_action` IS NOT NULL
GROUP BY `r`.`ai_action`
ORDER BY `recommendations` DESC
```

| ai_action | recommendations | decided | approved | adjusted | rejected |
|---|---|---|---|---|---|
| EXPEDITE_OPEN_PO | 217 | 1 | 1 | 0 | 0 |
| ORDER_NOW | 82 | 0 | 0 | 0 | 0 |
| MONITOR | 1 | 0 | 0 | 0 | 0 |

Answer: Would you prefer to see manager decisions on AI recommendations for a specific date instead of the latest available date?

Answer: Based on today’s recommendations in the data, managers have acted on **only 1** recommendation so far, and it was **approved**. Of the **217** **EXPEDITE_OPEN_PO** recommendations, **1** has been decided and **1 approved**; **ORDER_NOW** has **82** recommendations with **0** decisions, and **MONITOR** has **1** recommendation with **0** decisions. This means manager action is currently very limited, with decisions recorded only for **EXPEDITE_OPEN_PO**.
