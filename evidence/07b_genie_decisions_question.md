# Genie evidence: questions asked through the Conversation API (same path the app uses)

## Q: How are managers acting on today's AI recommendations?
Status: COMPLETED

Genie interpretation: You want to see how managers are responding to today's AI-generated replenishment recommendations, broken down by the type of AI action suggested.

```sql
SELECT `r`.`ai_action`, COUNT(`r`.`recommendation_id`) AS `recommendations`, COUNT(`d`.`decision_id`) AS `decided`, COUNT_IF(`d`.`decision` = 'APPROVED') AS `approved`, COUNT_IF(`d`.`decision` = 'ADJUSTED') AS `adjusted`, COUNT_IF(`d`.`decision` = 'REJECTED') AS `rejected`
FROM `juandiego_dev`.`harvest_lane`.`gold_replenishment_recommendations` `r`
LEFT JOIN `harvest_lane_ops`.`app`.`order_decisions` `d`
  ON `d`.`recommendation_id` = `r`.`recommendation_id`
GROUP BY `r`.`ai_action`
HAVING `r`.`ai_action` IS NOT NULL
ORDER BY `recommendations` DESC
```

| ai_action | recommendations | decided | approved | adjusted | rejected |
|---|---|---|---|---|---|
| EXPEDITE_OPEN_PO | 215 | 1 | 1 | 0 | 0 |
| ORDER_NOW | 82 | 0 | 0 | 0 | 0 |
| MONITOR | 3 | 0 | 0 | 0 | 0 |

Answer: Would you prefer to see manager decisions on AI recommendations for a specific date or date range instead of just today?

Answer: Managers have only acted on **1** of the visible AI recommendations, and that decision was **approved** for **EXPEDITE_OPEN_PO**. Across the 3 recommendation types shown, **ORDER_NOW** and **MONITOR** have **no manager decisions yet**, so visible manager action is currently concentrated in one action type.

- **EXPEDITE_OPEN_PO:** **215** recommendations, **1** decided, **1 approved**, **0 adjusted**, **0 rejected**
- **ORDER_NOW:** **82** recommendations, **0** decided
- **MONITOR:** **3** recommendations, **0** decided
