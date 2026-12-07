-- Lakebase (Postgres) grants for the Replenishment app's role (2b842c27-558b-4e5b-bee7-99ce384e5781).
-- The app reads the synced recommendations and writes its own app.order_decisions table.
GRANT USAGE ON SCHEMA harvest_lane TO "2b842c27-558b-4e5b-bee7-99ce384e5781";
GRANT SELECT ON ALL TABLES IN SCHEMA harvest_lane TO "2b842c27-558b-4e5b-bee7-99ce384e5781";
ALTER DEFAULT PRIVILEGES IN SCHEMA harvest_lane GRANT SELECT ON TABLES TO "2b842c27-558b-4e5b-bee7-99ce384e5781";
