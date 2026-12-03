-- Harvest Lane Markets | Lakeflow Declarative Pipeline | SILVER
-- Cleaned, typed, de-duplicated tables with data-quality expectations.

CREATE OR REFRESH MATERIALIZED VIEW dim_store (
  CONSTRAINT valid_store_id EXPECT (store_id IS NOT NULL) ON VIOLATION DROP ROW
)
COMMENT 'Stores: region, format and size factor.' TBLPROPERTIES ('quality' = 'silver')
AS SELECT store_id, store_name, region, format, CAST(size_factor AS DOUBLE) AS size_factor FROM bronze_stores;

CREATE OR REFRESH MATERIALIZED VIEW dim_product (
  sku STRING COMMENT 'Product id',
  product_name STRING,
  category STRING,
  unit_price DOUBLE COMMENT 'Regular shelf price (USD)',
  unit_cost DOUBLE COMMENT 'Landed unit cost (USD). Masked unless entitled.' MASK ${catalog}.${schema}.mask_unit_cost,
  shelf_life_days INT,
  is_perishable BOOLEAN,
  case_pack INT COMMENT 'Units per case (order multiple)',
  supplier_id STRING,
  CONSTRAINT valid_sku EXPECT (sku IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT positive_price EXPECT (unit_price > 0) ON VIOLATION DROP ROW
)
COMMENT 'Products: category, price, cost (masked), shelf life, case pack and supplier.' TBLPROPERTIES ('quality' = 'silver')
AS SELECT sku, product_name, category, CAST(unit_price AS DOUBLE) AS unit_price, CAST(unit_cost AS DOUBLE) AS unit_cost,
  CAST(shelf_life_days AS INT) AS shelf_life_days, CAST(is_perishable AS BOOLEAN) AS is_perishable,
  CAST(case_pack AS INT) AS case_pack, supplier_id
FROM bronze_products;

CREATE OR REFRESH MATERIALIZED VIEW dim_supplier
COMMENT 'Suppliers: contracted lead time and review period.' TBLPROPERTIES ('quality' = 'silver')
AS SELECT supplier_id, supplier_name, CAST(lead_time_days AS INT) AS contracted_lead_time_days,
  CAST(review_period_days AS INT) AS review_period_days FROM bronze_suppliers;

CREATE OR REFRESH MATERIALIZED VIEW silver_pos_sales (
  CONSTRAINT valid_keys EXPECT (store_id IS NOT NULL AND sku IS NOT NULL AND business_date IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT positive_units EXPECT (units_sold > 0) ON VIOLATION DROP ROW
)
COMMENT 'Daily store x SKU sales, de-duplicated (re-sent POS rows collapsed).' TBLPROPERTIES ('quality' = 'silver')
AS SELECT business_date, store_id, sku, MAX(units_sold) AS units_sold, MAX(net_sales) AS net_sales, COUNT(*) AS source_rows
FROM bronze_pos_sales GROUP BY business_date, store_id, sku;

CREATE OR REFRESH MATERIALIZED VIEW silver_inventory (
  CONSTRAINT valid_keys EXPECT (store_id IS NOT NULL AND sku IS NOT NULL AND snapshot_date IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT non_negative_on_hand EXPECT (on_hand_units >= 0) ON VIOLATION DROP ROW
)
COMMENT 'End-of-day on-hand units per store x SKU. Negative counts are dropped; missing snapshots stay missing.' TBLPROPERTIES ('quality' = 'silver')
AS SELECT snapshot_date, store_id, sku, on_hand_units FROM bronze_inventory;

CREATE OR REFRESH MATERIALIZED VIEW silver_deliveries (
  CONSTRAINT valid_keys EXPECT (po_id IS NOT NULL AND store_id IS NOT NULL AND sku IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT received_not_above_ordered EXPECT (qty_received IS NULL OR qty_received <= qty_ordered)
)
COMMENT 'Purchase orders with delivery outcome: lateness, fill rate and in-transit status.' TBLPROPERTIES ('quality' = 'silver')
AS SELECT po_id, store_id, sku, supplier_id, order_date, expected_date, delivered_date, qty_ordered,
  CAST(qty_received AS INT) AS qty_received,
  CASE WHEN delivered_date IS NULL THEN 'IN_TRANSIT' ELSE 'DELIVERED' END AS status,
  DATEDIFF(delivered_date, expected_date) AS days_late,
  delivered_date > expected_date AS is_late,
  qty_received / qty_ordered AS fill_rate
FROM bronze_deliveries;

CREATE OR REFRESH MATERIALIZED VIEW silver_promotions (
  CONSTRAINT valid_window EXPECT (end_date >= start_date) ON VIOLATION DROP ROW,
  CONSTRAINT valid_discount EXPECT (discount_pct > 0 AND discount_pct < 1) ON VIOLATION DROP ROW
)
COMMENT 'Promotion calendar by SKU and region (past and planned).' TBLPROPERTIES ('quality' = 'silver')
AS SELECT DISTINCT promo_id, sku, region, start_date, end_date, discount_pct, promo_type FROM bronze_promotions;
