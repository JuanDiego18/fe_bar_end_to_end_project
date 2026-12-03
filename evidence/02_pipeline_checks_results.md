| t | n |
|---|---|
| silver_pos_sales | 8043425 |
| silver_inventory | 8752137 |
| silver_deliveries | 2197387 |
| gold_store_sku_daily | 8760000 |
| gold_osa_kpis_daily | 23360 |
| bronze_pos_sales | 8056220 |
| bronze_inventory | 8759100 |
| gold_stockout_features | 8760000 |
| dataset | expectation | passed | failed |
|---|---|---|---|
| juandiego_dev.harvest_lane.silver_inventory | non_negative_on_hand | 8752137 | 6963 |
| osa_pct | stockout_rate_promo | stockout_rate_non_promo | net_sales_usd | est_lost_sales_usd | est_lost_share |
|---|---|---|---|---|---|
| 0.9499 | 0.1613 | 0.0416 | 2.33276402E8 | 7283855.0 | 0.0303 |
| estimated_lost_units | true_lost_units | estimate_to_truth_ratio |
|---|---|---|
| 1982418.0 | 2302336 | 0.861 |
| category | promo_discount | promo_lift | in_stock_promo_days |
|---|---|---|---|
| Bakery | 0.1 | 1.46 | 3150 |
| Bakery | 0.25 | 1.52 | 5037 |
| Bakery | 0.35 | 2.51 | 3188 |
| Beverages | 0.1 | 1.12 | 14919 |
| Beverages | 0.25 | 1.6 | 16985 |
| Beverages | 0.35 | 1.77 | 13056 |
| Dairy | 0.1 | 1.28 | 14411 |
| Dairy | 0.25 | 1.5 | 11407 |
| Dairy | 0.35 | 1.82 | 8806 |
| Dry Grocery | 0.1 | 1.24 | 21354 |
| Dry Grocery | 0.25 | 1.43 | 23068 |
| Dry Grocery | 0.35 | 1.88 | 22012 |
| Fresh Produce | 0.1 | 1.28 | 13145 |
| Fresh Produce | 0.25 | 1.6 | 12556 |
| Fresh Produce | 0.35 | 1.93 | 11616 |
| Frozen | 0.1 | 1.22 | 9147 |
| Frozen | 0.25 | 1.36 | 11458 |
| Frozen | 0.35 | 1.83 | 6306 |
| Household | 0.1 | 1.24 | 8897 |
| Household | 0.25 | 1.58 | 8064 |
| Household | 0.35 | 1.74 | 8600 |
| Meat & Seafood | 0.1 | 1.37 | 6214 |
| Meat & Seafood | 0.25 | 1.67 | 7291 |
| Meat & Seafood | 0.35 | 1.9 | 5593 |
