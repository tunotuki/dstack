-- BigQuery only. Who read or wrote one table, from INFORMATION_SCHEMA.JOBS.
-- Fill `region` (us, eu, asia-northeast1, ...), `project`, `dataset`, `table`,
-- and `days` (at most 180, the view's retention).
-- Needs bigquery.jobs.listAll and bigquery.jobs.create on the project
-- (BigQuery Resource Viewer and BigQuery Job User). Counts query jobs that
-- finished without error: EXTRACT (export to Cloud Storage) and COPY jobs
-- that read the table are not counted, and a write through a partition
-- decorator (table$YYYYMMDD) does not match the table name. A query on a view lists the view's base tables, so
-- a read through a view counts as a read of its base tables; a cached result
-- has no referenced_tables, so a reader served from the cache is not listed.
-- Returns one row per principal, access (read or write), and statement type.
-- Not a complete audit. JOBS holds only jobs run in this project and region:
-- a reader querying from another project is missing, so run this in every
-- project that may read the table, or use region-<r>.INFORMATION_SCHEMA
-- .JOBS_BY_ORGANIZATION (bigquery.jobs.listAll on the organization; misses
-- projects in other organizations). Reads that create no job are missing:
-- the BigQuery Storage Read API (Spark, Dataflow, BI and pandas connectors),
-- tabledata.list, and the console preview. For every reader, use the
-- Data Access audit logs (TableDataRead, BigQueryRead.ReadRows).
with touched as (
  select
    j.job_id,
    j.user_email,
    j.statement_type,
    j.creation_time,
    case
      when j.destination_table.project_id = '{{project}}'
        and j.destination_table.dataset_id = '{{dataset}}'
        and j.destination_table.table_id = '{{table}}' then 'write'
      else 'read'
    end as access
  from `region-{{region}}`.INFORMATION_SCHEMA.JOBS as j
  left join unnest(j.referenced_tables) as r
  where j.creation_time >= timestamp_sub(current_timestamp(), interval {{days}} day)
    and j.job_type = 'QUERY'
    and j.state = 'DONE'
    and j.error_result is null
    and (
      (r.project_id = '{{project}}' and r.dataset_id = '{{dataset}}' and r.table_id = '{{table}}')
      or (j.destination_table.project_id = '{{project}}'
        and j.destination_table.dataset_id = '{{dataset}}'
        and j.destination_table.table_id = '{{table}}')
    )
)

select
  user_email,
  access,
  statement_type,
  count(distinct job_id) as jobs,
  max(creation_time) as last_at
from touched
group by user_email, access, statement_type
order by last_at desc
