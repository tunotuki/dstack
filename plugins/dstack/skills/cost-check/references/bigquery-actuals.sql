-- Actual bytes per BigQuery job, in the shape compare-estimate.sql reads as
-- its actuals. Fill in the region (such as us), the days to look back, and a
-- list of quoted job ids. Each label is the job id, so give each estimate the
-- same label. The creation_time filter prunes the view's partitions.
-- total_bytes_processed is null for a running job and for a job that read a
-- table with a row-level access policy; keep it null, and compare-estimate.sql
-- returns bytes_unknown for that label.
-- Not run by dstack's tests. The columns follow the INFORMATION_SCHEMA.JOBS
-- reference (https://docs.cloud.google.com/bigquery/docs/information-schema-jobs),
-- and the query is unverified against BigQuery.
select
  job_id as label,
  total_bytes_processed as bytes_processed,
  total_bytes_billed as bytes_billed,
  cache_hit
from `region-{{region}}`.INFORMATION_SCHEMA.JOBS
where creation_time >= timestamp_sub(current_timestamp(), interval {{days}} day)
  and job_id in ({{job_ids}})
