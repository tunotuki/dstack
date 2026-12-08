-- BigQuery only. Not run on BigQuery. One row per read of a published table,
-- in the shape unused-tables.sql expects as {{reads}}.
-- Fill `region` (us, eu, asia-northeast1, ...), `project`, `datasets` (a list
-- such as 'marts', 'serve'), `days` (at most 180, the view's retention), and
-- `pipeline_accounts` (the service accounts of the pipeline itself, whose reads
-- are not consumers).
-- Built from the same view and with the same limits as data-protection's
-- table-access-log.sql: only completed query jobs of this project and region,
-- no EXTRACT or COPY jobs, no reads that create no job (Storage Read API
-- connectors, tabledata.list, console preview), no cached results, and a read
-- through a view is listed against the view's base tables. Run it in every
-- project that may read the tables, or use the Data Access audit logs.
-- Needs bigquery.jobs.listAll and bigquery.jobs.create on the project.
select
  concat(r.dataset_id, '.', r.table_id) as table_name,
  j.user_email as reader,
  j.creation_time as read_at
from `region-{{region}}`.INFORMATION_SCHEMA.JOBS as j
cross join unnest(j.referenced_tables) as r
where j.creation_time >= timestamp_sub(current_timestamp(), interval {{days}} day)
  and j.job_type = 'QUERY'
  and j.state = 'DONE'
  and j.error_result is null
  and r.project_id = '{{project}}'
  and r.dataset_id in ({{datasets}})
  and j.user_email not in ({{pipeline_accounts}})
