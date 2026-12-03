-- Lakebase (Postgres) grants for the Replenishment app's role (b7bbfe95-3b06-4fc8-b82a-230482343bcd).
-- The app reads the synced recommendations and writes its own app.order_decisions table.
GRANT USAGE ON SCHEMA harvest_lane TO "b7bbfe95-3b06-4fc8-b82a-230482343bcd";
GRANT SELECT ON ALL TABLES IN SCHEMA harvest_lane TO "b7bbfe95-3b06-4fc8-b82a-230482343bcd";
ALTER DEFAULT PRIVILEGES IN SCHEMA harvest_lane GRANT SELECT ON TABLES TO "b7bbfe95-3b06-4fc8-b82a-230482343bcd";
