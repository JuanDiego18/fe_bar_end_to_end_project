-- Grants for the Replenishment app's service principal (b7bbfe95-3b06-4fc8-b82a-230482343bcd).
-- Genie answers in the app run as this principal, so it needs read access to the gold tables,
-- and an entitlement in access_region_map (otherwise the row filter returns no rows).
GRANT USE CATALOG ON CATALOG juandiego_dev TO `b7bbfe95-3b06-4fc8-b82a-230482343bcd`;
GRANT USE SCHEMA, SELECT ON SCHEMA juandiego_dev.harvest_lane TO `b7bbfe95-3b06-4fc8-b82a-230482343bcd`;
GRANT EXECUTE ON FUNCTION juandiego_dev.harvest_lane.region_row_filter TO `b7bbfe95-3b06-4fc8-b82a-230482343bcd`;
GRANT EXECUTE ON FUNCTION juandiego_dev.harvest_lane.mask_unit_cost TO `b7bbfe95-3b06-4fc8-b82a-230482343bcd`;
MERGE INTO juandiego_dev.harvest_lane.access_region_map t
USING (SELECT 'b7bbfe95-3b06-4fc8-b82a-230482343bcd' AS principal, 'ALL' AS region, FALSE AS can_see_unit_cost) s
ON t.principal = s.principal AND t.region = s.region WHEN NOT MATCHED THEN INSERT *;
SELECT * FROM juandiego_dev.harvest_lane.access_region_map
GRANT USE CATALOG ON CATALOG harvest_lane_ops TO `b7bbfe95-3b06-4fc8-b82a-230482343bcd`;
GRANT USE SCHEMA, SELECT ON SCHEMA harvest_lane_ops.app TO `b7bbfe95-3b06-4fc8-b82a-230482343bcd`;
