# Genie evidence: questions asked through the Conversation API (same path the app uses)

## Q: Which 10 stores had the most estimated lost sales from stockouts last month?
Status: COMPLETED

Genie interpretation: You want to see the top 10 stores ranked by the total estimated lost sales due to stockouts during the last month in the data. The results also show the region for each store and the total number of stockout days for that period.

```sql
SELECT `s`.`store_name`, `s`.`region`, ROUND(SUM(`d`.`est_lost_sales_usd`)) AS `est_lost_sales_usd`, SUM(CAST(`d`.`is_stockout` AS INT)) AS `stockout_days`
FROM `juandiego_dev`.`harvest_lane`.`gold_store_sku_daily` AS `d`
JOIN `juandiego_dev`.`harvest_lane`.`dim_store` AS `s`
  ON `d`.`store_id` = `s`.`store_id`
WHERE `d`.`date` >= TRUNC(ADD_MONTHS((SELECT MAX(`date`) FROM `juandiego_dev`.`harvest_lane`.`gold_store_sku_daily`), -1), 'MM')
  AND `d`.`date` < TRUNC((SELECT MAX(`date`) FROM `juandiego_dev`.`harvest_lane`.`gold_store_sku_daily`), 'MM')
  AND `s`.`store_name` IS NOT NULL
  AND `s`.`region` IS NOT NULL
GROUP BY `s`.`store_name`, `s`.`region`
ORDER BY `est_lost_sales_usd` DESC
LIMIT 10
```

| store_name | region | est_lost_sales_usd | stockout_days |
|---|---|---|---|
| Harvest Lane #12 (West) | West | 10668.0 | 409 |
| Harvest Lane #21 (West) | West | 10373.0 | 409 |
| Harvest Lane #33 (East) | East | 10296.0 | 436 |
| Harvest Lane #16 (West) | West | 9290.0 | 408 |
| Harvest Lane #2 (East) | East | 9098.0 | 382 |
| Harvest Lane #18 (West) | West | 9051.0 | 464 |
| Harvest Lane #4 (West) | West | 8191.0 | 425 |
| Harvest Lane #36 (West) | West | 7847.0 | 425 |
| Harvest Lane #20 (South) | South | 7791.0 | 439 |
| Harvest Lane #35 (West) | West | 7640.0 | 421 |

Answer: Last month, the 10 stores with the highest **estimated lost sales from stockouts** were:
- **Harvest Lane #12 (West)** — **$10,668** estimated lost sales, **409** stockout days
- **Harvest Lane #21 (West)** — **$10,373** estimated lost sales, **409** stockout days
- **Harvest Lane #33 (East)** — **$10,296** estimated lost sales, **436** stockout days
- **Harvest Lane #16 (West)** — **$9,290** estimated lost sales, **408** stockout days
- **Harvest Lane #2 (East)** — **$9,098** estimated lost sales, **382** stockout days

Across all 10 stores shown, estimated lost sales ranged from **$7,640** to **$10,668**, and **6 of the 10** stores were in the **West** region.

## Q: How much worse is availability during promotions?
Status: COMPLETED

Genie interpretation: You want to see how stockout rates and estimated lost sales differ between products on promotion and those at regular price.

```sql
SELECT CASE WHEN `is_promo` THEN 'On promotion' ELSE 'Regular price' END AS `price_state`, ROUND(100 * AVG(CAST(`is_stockout` AS DOUBLE)), 1) AS `stockout_rate_pct`, ROUND(SUM(`est_lost_sales_usd`)) AS `est_lost_sales_usd` FROM `juandiego_dev`.`harvest_lane`.`gold_store_sku_daily` GROUP BY ALL
```

| price_state | stockout_rate_pct | est_lost_sales_usd |
|---|---|---|
| Regular price | 4.2 | 5262732.0 |
| On promotion | 16.1 | 2021123.0 |

Answer: Availability is **11.9 percentage points worse** during promotions: the stockout rate is **16.1%** on promotion versus **4.2%** at regular price, which implies OSA of **83.9%** versus **95.8%**. Estimated lost sales in the results are **$2,021,123** for promoted items and **$5,262,732** for regular-price items; across these 2 groups, promotions are clearly associated with lower availability.

## Q: Which category had the lowest on-shelf availability in November 2026, and how much did it lose?
Status: COMPLETED

Genie interpretation: You want to know which product category had the lowest on-shelf availability percentage in November 2026 and the estimated lost sales in dollars for that category.

```sql
WITH category_agg AS (
  SELECT
    `category`,
    ROUND(100 * (1 - try_divide(SUM(`stockout_days`),SUM(`store_sku_days`))), 1) AS `osa_pct`,
    SUM(`est_lost_sales_usd`) AS `est_lost_sales_usd`
  FROM `juandiego_dev`.`harvest_lane`.`gold_osa_kpis_daily`
  WHERE `date` BETWEEN DATE('2026-11-01') AND DATE('2026-11-30')
    AND `category` IS NOT NULL
  GROUP BY `category`
), ranked AS (
  SELECT
    `category`,
    `osa_pct`,
    `est_lost_sales_usd`,
    RANK() OVER (ORDER BY `osa_pct` ASC) AS `rnk`
  FROM category_agg
)
SELECT
  `category`,
  `osa_pct`,
  `est_lost_sales_usd`
FROM ranked
WHERE `rnk` = 1
```

| category | osa_pct | est_lost_sales_usd |
|---|---|---|
| Meat & Seafood | 88.2 | 62950.435730327874 |

Answer: In November 2026, **Meat & Seafood** had the lowest on-shelf availability at **88.2%** and **estimated** lost sales of **$62,950.44**. Based on the result shown, **Meat & Seafood** was the weakest-performing category for shelf availability in that month.

## Q: Which suppliers have the worst on-time rate in the last 90 days?
Status: COMPLETED

Genie interpretation: You want to see a list of suppliers ranked by their on-time delivery rate over the last 90 days, showing those with the worst rates first.

```sql
SELECT `v`.`supplier_name`, ROUND(100 * `p`.`on_time_rate_90d`, 1) AS `on_time_pct`, ROUND(100 * `p`.`fill_rate_90d`, 1) AS `fill_rate_pct`, `p`.`deliveries_90d`
FROM `juandiego_dev`.`harvest_lane`.`gold_supplier_performance_daily` AS `p`
JOIN `juandiego_dev`.`harvest_lane`.`dim_supplier` AS `v`
  ON `p`.`supplier_id` = `v`.`supplier_id`
WHERE `p`.`date` = (SELECT MAX(`date`) FROM `juandiego_dev`.`harvest_lane`.`gold_supplier_performance_daily`)
ORDER BY `on_time_pct` ASC
```

| supplier_name | on_time_pct | fill_rate_pct | deliveries_90d |
|---|---|---|---|
| Supplier C Distribution | 75.8 | 98.5 | 10036 |
| Supplier A Distribution | 76.8 | 97.8 | 17414 |
| Supplier H Distribution | 79.6 | 99.3 | 16451 |
| Supplier G Distribution | 80.1 | 97.4 | 18993 |
| Supplier D Distribution | 80.6 | 98.0 | 22825 |
| Supplier B Distribution | 80.8 | 99.3 | 36063 |
| Supplier J Distribution | 83.0 | 97.6 | 24856 |
| Supplier L Distribution | 85.1 | 99.5 | 22582 |
| Supplier F Distribution | 86.6 | 99.2 | 19662 |
| Supplier I Distribution | 95.7 | 96.3 | 38627 |
| Supplier E Distribution | 95.8 | 97.6 | 24747 |
| Supplier K Distribution | 96.6 | 97.9 | 18468 |

Answer: The suppliers with the **worst on-time rates** in the latest 90-day snapshot are shown below. Across all **12 suppliers**, on-time performance ranges from **75.8%** to **96.6%**, with the weakest suppliers all below **81%**.

Some of the lowest values are:
- **Supplier C Distribution** — **75.8%** on-time, **98.5%** fill rate, **10,036** deliveries
- **Supplier A Distribution** — **76.8%** on-time, **97.8%** fill rate, **17,414** deliveries
- **Supplier H Distribution** — **79.6%** on-time, **99.3%** fill rate, **16,451** deliveries
- **Supplier G Distribution** — **80.1%** on-time, **97.4%** fill rate, **18,993** deliveries
- **Supplier D Distribution** — **80.6%** on-time, **98.0%** fill rate, **22,825** deliveries
