# Genie evidence: questions asked through the Conversation API (same path the app uses)

## Q: Which 10 stores had the most estimated lost sales from stockouts last month?
Status: COMPLETED

Genie interpretation: You want to see the top 10 stores ranked by the total estimated lost sales due to stockouts during the last month, along with their regions and the total number of stockout days.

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

Answer: Here are the **10 stores** with the highest **estimated** lost sales from stockouts last month; the highest was **Harvest Lane #12 (West)** at **$10,668**, and the lowest among this top 10 was **Harvest Lane #35 (West)** at **$7,640**.

- **Harvest Lane #12 (West)** — **West** — **$10,668** estimated lost sales, **409** stockout days
- **Harvest Lane #21 (West)** — **West** — **$10,373** estimated lost sales, **409** stockout days
- **Harvest Lane #33 (East)** — **East** — **$10,296** estimated lost sales, **436** stockout days
- **Harvest Lane #16 (West)** — **West** — **$9,290** estimated lost sales, **408** stockout days
- **Harvest Lane #2 (East)** — **East** — **$9,098** estimated lost sales, **382** stockout days

Within this top 10, the **West region** appears most often with **7 of 10 stores**, and stockout days range from **382** to **464**.

## Q: How much worse is availability during promotions?
Status: COMPLETED

Genie interpretation: You want to see how much worse stock availability is during promotions compared to regular pricing.

```sql
SELECT CASE WHEN `is_promo` THEN 'On promotion' ELSE 'Regular price' END AS `price_state`, ROUND(100 * AVG(CAST(`is_stockout` AS DOUBLE)), 1) AS `stockout_rate_pct`, SUM(`est_lost_sales_usd`) AS `est_lost_sales_usd` FROM `juandiego_dev`.`harvest_lane`.`gold_store_sku_daily` GROUP BY CASE WHEN `is_promo` THEN 'On promotion' ELSE 'Regular price' END
```

| price_state | stockout_rate_pct | est_lost_sales_usd |
|---|---|---|
| Regular price | 4.2 | 5262732.325300328 |
| On promotion | 16.1 | 2021122.551198283 |

Answer: Would you prefer to see availability measured as on-shelf availability percentage instead of stockout rate?

Answer: Availability is **worse during promotions**: the stockout rate is **16.1%** on promotion versus **4.2%** at regular price, a gap of **11.9 percentage points**. Based on these two groups, promotions are associated with much lower on-shelf availability and **estimated** lost sales of about **$2.0M** versus **$5.3M** at regular price.

## Q: Which category had the lowest on-shelf availability in November 2026, and how much did it lose?
Status: COMPLETED

Genie interpretation: You want to know which product category had the lowest on-shelf availability percentage in November 2026 and the estimated lost sales in dollars for that category during that month.

```sql
WITH `category_kpis` AS (
  SELECT
    `category`,
    ROUND(100 * (1 - try_divide(SUM(`stockout_days`),SUM(`store_sku_days`))), 1) AS `osa_pct`,
    ROUND(SUM(`est_lost_sales_usd`)) AS `est_lost_sales_usd`
  FROM `juandiego_dev`.`harvest_lane`.`gold_osa_kpis_daily`
  WHERE `date` BETWEEN DATE('2026-11-01') AND DATE('2026-11-30')
    AND `category` IS NOT NULL
  GROUP BY `category`
), `ranked` AS (
  SELECT
    `category`,
    `osa_pct`,
    `est_lost_sales_usd`,
    RANK() OVER (ORDER BY `osa_pct` ASC) AS `rnk`
  FROM `category_kpis`
)
SELECT
  `category`,
  `osa_pct`,
  `est_lost_sales_usd`
FROM `ranked`
WHERE `rnk` <= 1
```

| category | osa_pct | est_lost_sales_usd |
|---|---|---|
| Meat & Seafood | 88.2 | 62950.0 |

Answer: In November 2026, **Meat & Seafood** had the lowest on-shelf availability at **88.2%** and **estimated** lost sales of **$62,950**. Based on the result shown, **Meat & Seafood** was the lowest-performing category for shelf availability that month.

## Q: Which suppliers have the worst on-time rate in the last 90 days?
Status: COMPLETED

Genie interpretation: You're asking to see which suppliers have the worst on-time delivery rates over the last 90 days.

```sql
SELECT `v`.`supplier_name`, ROUND(100 * `p`.`on_time_rate_90d`, 1) AS `on_time_pct`, ROUND(100 * `p`.`fill_rate_90d`, 1) AS `fill_rate_pct`, `p`.`deliveries_90d`
FROM `juandiego_dev`.`harvest_lane`.`gold_supplier_performance_daily` AS `p`
JOIN `juandiego_dev`.`harvest_lane`.`dim_supplier` AS `v`
  ON `p`.`supplier_id` = `v`.`supplier_id`
WHERE `p`.`date` = (
  SELECT MAX(`date`) FROM `juandiego_dev`.`harvest_lane`.`gold_supplier_performance_daily`
)
  AND `v`.`supplier_name` IS NOT NULL
  AND `p`.`on_time_rate_90d` IS NOT NULL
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

Answer: The suppliers with the **worst on-time rates** in the latest 90-day view are shown below; across all **12 suppliers**, on-time performance ranges from **75.8%** to **96.6%**.

- **Supplier C Distribution** — **75.8%** on-time, **98.5%** fill rate, **10,036** deliveries
- **Supplier A Distribution** — **76.8%** on-time, **97.8%** fill rate, **17,414** deliveries
- **Supplier H Distribution** — **79.6%** on-time, **99.3%** fill rate, **16,451** deliveries
- **Supplier G Distribution** — **80.1%** on-time, **97.4%** fill rate, **18,993** deliveries
- **Supplier D Distribution** — **80.6%** on-time, **98.0%** fill rate, **22,825** deliveries
