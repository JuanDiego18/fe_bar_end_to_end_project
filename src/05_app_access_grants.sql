-- Grants for the Replenishment app's service principal (2b842c27-558b-4e5b-bee7-99ce384e5781).
-- Genie answers in the app run as this principal, so it needs read access to the gold tables,
-- and an entitlement in access_region_map (otherwise the row filter returns no rows).
GRANT USE CATALOG ON CATALOG juandiego_dev TO `2b842c27-558b-4e5b-bee7-99ce384e5781`;
GRANT USE SCHEMA, SELECT ON SCHEMA juandiego_dev.harvest_lane TO `2b842c27-558b-4e5b-bee7-99ce384e5781`;
GRANT EXECUTE ON FUNCTION juandiego_dev.harvest_lane.region_row_filter TO `2b842c27-558b-4e5b-bee7-99ce384e5781`;
GRANT EXECUTE ON FUNCTION juandiego_dev.harvest_lane.mask_unit_cost TO `2b842c27-558b-4e5b-bee7-99ce384e5781`;
MERGE INTO juandiego_dev.harvest_lane.access_region_map t
USING (SELECT '2b842c27-558b-4e5b-bee7-99ce384e5781' AS principal, 'ALL' AS region, FALSE AS can_see_unit_cost) s
ON t.principal = s.principal AND t.region = s.region WHEN NOT MATCHED THEN INSERT *;
SELECT * FROM juandiego_dev.harvest_lane.access_region_map
GRANT USE CATALOG ON CATALOG harvest_lane_ops TO `2b842c27-558b-4e5b-bee7-99ce384e5781`;
GRANT USE SCHEMA, SELECT ON SCHEMA harvest_lane_ops.app TO `2b842c27-558b-4e5b-bee7-99ce384e5781`;
