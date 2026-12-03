# Databricks notebook source
# MAGIC %md
# MAGIC # 05 · Refresh the Lakebase synced table
# MAGIC Copies today's `gold_replenishment_recommendations` (Delta) into Lakebase Postgres
# MAGIC (`harvest_lane.replenishment_recommendations_synced`), which the Replenishment app reads with low latency.

# COMMAND ----------

dbutils.widgets.text("synced_table", "harvest_lane_ops.harvest_lane.replenishment_recommendations_synced")
SYNCED = dbutils.widgets.get("synced_table")

import time
from databricks.sdk import WorkspaceClient
w = WorkspaceClient()
st = w.database.get_synced_database_table(SYNCED)
pipeline_id = st.data_synchronization_status.pipeline_id
update = w.pipelines.start_update(pipeline_id)
print(f"started sync update {update.update_id} on pipeline {pipeline_id}")
while True:
    u = w.pipelines.get_update(pipeline_id, update.update_id).update
    if u.state.value in ("COMPLETED", "FAILED", "CANCELED"):
        break
    time.sleep(15)
print("sync update state:", u.state.value)
assert u.state.value == "COMPLETED", "Lakebase sync failed"
rows = spark.sql(f"SELECT COUNT(*) AS n, MAX(score_date) AS score_date FROM {SYNCED}").first()
print(f"Lakebase now holds {rows.n} recommendations for {rows.score_date}")
dbutils.notebook.exit(f"rows={rows.n};score_date={rows.score_date}")
