-- Harvest Lane Markets | Lakeflow Declarative Pipeline | BRONZE
-- Incremental ingestion of the raw source feeds with Auto Loader (read_files STREAM).
-- Every row keeps the source file path and ingestion time for lineage and replay.

CREATE OR REFRESH STREAMING TABLE bronze_pos_sales
COMMENT 'Raw daily POS extracts (one CSV per business day). Only SKUs that sold appear; may contain re-sent duplicate rows.'
TBLPROPERTIES ('quality' = 'bronze')
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('${raw_path}/pos_sales/', format => 'csv', header => true,
  schemaHints => 'business_date DATE, store_id STRING, sku STRING, units_sold INT, net_sales DOUBLE');

CREATE OR REFRESH STREAMING TABLE bronze_inventory
COMMENT 'Raw end-of-day inventory snapshots from the store inventory system (JSON lines per day). May have gaps and negative counts.'
TBLPROPERTIES ('quality' = 'bronze')
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('${raw_path}/inventory/', format => 'json',
  schemaHints => 'snapshot_date DATE, store_id STRING, sku STRING, on_hand_units INT');

CREATE OR REFRESH STREAMING TABLE bronze_deliveries
COMMENT 'Raw purchase orders and receipts (supplier ASN / store receiving). In-transit orders have no delivered_date yet.'
TBLPROPERTIES ('quality' = 'bronze')
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('${raw_path}/deliveries/', format => 'csv', header => true,
  schemaHints => 'po_id STRING, store_id STRING, sku STRING, supplier_id STRING, order_date DATE, expected_date DATE, delivered_date DATE, qty_ordered INT, qty_received DOUBLE');

CREATE OR REFRESH STREAMING TABLE bronze_promotions
COMMENT 'Raw merchandising promotion calendar, including promotions planned for the coming weeks.'
TBLPROPERTIES ('quality' = 'bronze')
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('${raw_path}/promotions/', format => 'csv', header => true,
  schemaHints => 'promo_id STRING, sku STRING, region STRING, start_date DATE, end_date DATE, discount_pct DOUBLE, promo_type STRING');

CREATE OR REFRESH MATERIALIZED VIEW bronze_stores
COMMENT 'Store master data (latest file).' TBLPROPERTIES ('quality' = 'bronze')
AS SELECT * FROM read_files('${raw_path}/master/stores.csv', format => 'csv', header => true);

CREATE OR REFRESH MATERIALIZED VIEW bronze_products
COMMENT 'Product master data (latest file).' TBLPROPERTIES ('quality' = 'bronze')
AS SELECT * FROM read_files('${raw_path}/master/products.csv', format => 'csv', header => true);

CREATE OR REFRESH MATERIALIZED VIEW bronze_suppliers
COMMENT 'Supplier master data (latest file).' TBLPROPERTIES ('quality' = 'bronze')
AS SELECT * FROM read_files('${raw_path}/master/suppliers.csv', format => 'csv', header => true);
