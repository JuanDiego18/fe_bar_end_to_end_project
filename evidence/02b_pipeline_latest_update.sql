WITH last_update AS (
  SELECT origin.update_id FROM juandiego_dev.harvest_lane.event_log_8e43b7df_d84e_443e_9b34_aeac92d3aa08
  WHERE event_type = 'create_update' ORDER BY timestamp DESC LIMIT 1)
SELECT origin.flow_name AS flow, details:flow_progress:status::string AS status,
  details:flow_progress:metrics:num_output_rows::bigint AS output_rows, MAX(timestamp) AS at
FROM juandiego_dev.harvest_lane.event_log_8e43b7df_d84e_443e_9b34_aeac92d3aa08
WHERE event_type = 'flow_progress' AND origin.update_id = (SELECT update_id FROM last_update)
  AND details:flow_progress:status::string IN ('COMPLETED', 'FAILED', 'SKIPPED')
GROUP BY ALL ORDER BY at
