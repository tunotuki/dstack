-- Top BigQuery consumers over a window: bytes billed per user and per
-- statement, largest first. Fill in the region (such as us) and the days to
-- look back. Use the job ids it returns with bigquery-actuals.sql to read one
-- job. The view covers the project you query and the one region you name, so
-- say both when you report. The creation_time filter prunes the view's
-- partitions. total_bytes_billed is null for a job that did not bill (such as
-- a running job); a SCRIPT row summarizes its child jobs, so it is left out to
-- avoid counting them twice (bigquery.md); coalesce keeps the sum honest, and jobs counts every job.
-- The columns follow the INFORMATION_SCHEMA.JOBS reference
-- (https://docs.cloud.google.com/bigquery/docs/information-schema-jobs). Not run
-- by dstack's tests and not yet run on BigQuery; verify on a sandbox project
-- before you quote its output. Pass the file to bq on standard input
-- (bigquery.md).
select
  user_email,
  statement_type,
  count(*) as jobs,
  sum(coalesce(total_bytes_billed, 0)) as bytes_billed,
  max(total_bytes_billed) as largest_job_bytes,
  array_agg(job_id order by coalesce(total_bytes_billed, 0) desc limit 3) as top_job_ids
from `region-{{region}}`.INFORMATION_SCHEMA.JOBS
where creation_time >= timestamp_sub(current_timestamp(), interval {{days}} day)
  and job_type = 'QUERY'
  and coalesce(statement_type, '') != 'SCRIPT'
group by user_email, statement_type
order by bytes_billed desc
limit 20
