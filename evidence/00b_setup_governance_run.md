# Run evidence: 31c59d68-835b-481f-b74b-055316782fe6
- Job run: https://adb-7405607318188866.6.azuredatabricks.net/?o=7405607318188866#job/321688797384608/run/1079470548505206
- Result: SUCCESS · started 1796259677140 (epoch ms) · duration 32 s
- Exported from the actual job run (code and outputs as text).

# 00 · Unity Catalog setup and governance primitives
Runs before the Lakeflow pipeline, which references the row filter and column mask created here.
* `access_region_map`: entitlements as data (who sees which region, who sees unit cost).
* `region_row_filter`: regional managers only see their region's stores (applied in the pipeline DDL).
* `mask_unit_cost`: unit cost (margin-sensitive) is masked unless entitled.

## Cell 2
```python
dbutils.widgets.text("catalog", "juandiego_dev")
dbutils.widgets.text("schema", "harvest_lane")
CATALOG, SCHEMA = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")
FQ = f"{CATALOG}.{SCHEMA}"

statements = [
    f"CREATE SCHEMA IF NOT EXISTS {FQ} COMMENT 'Harvest Lane Markets - stockout prevention data product (synthetic data, FE Bar build)'",
    f"CREATE VOLUME IF NOT EXISTS {FQ}.raw COMMENT 'Landing zone for raw source files (POS, inventory, deliveries, promotions, master data)'",
    f"""CREATE TABLE IF NOT EXISTS {FQ}.access_region_map (
          principal STRING COMMENT 'User email or service principal application id',
          region STRING COMMENT 'North | South | East | West | ALL',
          can_see_unit_cost BOOLEAN COMMENT 'TRUE for supply-chain finance / leadership')
        COMMENT 'Entitlements used by the region row filter and the unit-cost column mask.'""",
    f"""MERGE INTO {FQ}.access_region_map t
        USING (SELECT current_user() AS principal, 'ALL' AS region, TRUE AS can_see_unit_cost) s
        ON t.principal = s.principal AND t.region = s.region WHEN NOT MATCHED THEN INSERT *""",
    # NOTE: the parameter is deliberately NOT called `region`: inside the subquery that name would resolve to
    # access_region_map.region and the filter would always return TRUE (caught by evidence/03_row_filter_test).
    f"""CREATE OR REPLACE FUNCTION {FQ}.region_row_filter(row_region STRING) RETURNS BOOLEAN
        COMMENT 'Row filter: TRUE when the caller is entitled to the row region in access_region_map (or to ALL).'
        RETURN EXISTS (SELECT 1 FROM {FQ}.access_region_map m
                       WHERE m.principal = current_user() AND (m.region = 'ALL' OR m.region = row_region))""",
    f"""CREATE OR REPLACE FUNCTION {FQ}.mask_unit_cost(unit_cost DOUBLE) RETURNS DOUBLE
        COMMENT 'Column mask: returns unit_cost only when the caller has can_see_unit_cost in access_region_map.'
        RETURN CASE WHEN EXISTS (SELECT 1 FROM {FQ}.access_region_map m
                                 WHERE m.principal = current_user() AND m.can_see_unit_cost) THEN unit_cost END""",
]
for s in statements:
    spark.sql(s)
    print("OK:", " ".join(s.split())[:110])
display(spark.sql(f"SELECT * FROM {FQ}.access_region_map"))
```
Output:
```
OK: CREATE SCHEMA IF NOT EXISTS juandiego_dev.harvest_lane COMMENT 'Harvest Lane Markets - stockout prevention dat
OK: CREATE VOLUME IF NOT EXISTS juandiego_dev.harvest_lane.raw COMMENT 'Landing zone for raw source files (POS, in
OK: CREATE TABLE IF NOT EXISTS juandiego_dev.harvest_lane.access_region_map ( principal STRING COMMENT 'User email
OK: MERGE INTO juandiego_dev.harvest_lane.access_region_map t USING (SELECT current_user() AS principal, 'ALL' AS 
OK: CREATE OR REPLACE FUNCTION juandiego_dev.harvest_lane.region_row_filter(row_region STRING) RETURNS BOOLEAN COM
OK: CREATE OR REPLACE FUNCTION juandiego_dev.harvest_lane.mask_unit_cost(unit_cost DOUBLE) RETURNS DOUBLE COMMENT
```
