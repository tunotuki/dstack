-- Who read one BigQuery table, and how often, over the last days. Fill in the
-- region (such as us), the days to look back (at most 180, the view's
-- retention), and the project, dataset, and table of the table you change.
-- Cache hits do not record their referenced tables, so a reader served from
-- cache in the window is missing. A reader that goes through a view shows the
-- view in referenced_logical_views and its base tables in referenced_tables.
-- Not run by dstack's tests. The columns follow the INFORMATION_SCHEMA.JOBS
-- reference (https://docs.cloud.google.com/bigquery/docs/information-schema-jobs),
-- and the query is unverified against BigQuery. Querying the view across the
-- project needs bigquery.jobs.listAll.
select
  user_email,
  job_type,
  statement_type,
  count(*) as jobs,
  max(creation_time) as last_read,
  any_value(query) as sample_query
from `region-{{region}}`.INFORMATION_SCHEMA.JOBS,
  unnest(referenced_tables) as referenced
where creation_time >= timestamp_sub(current_timestamp(), interval {{days}} day)
  and referenced.project_id = '{{project}}'
  and referenced.dataset_id = '{{dataset}}'
  and referenced.table_id = '{{table}}'
  and (statement_type is null or statement_type <> 'SCRIPT')
group by user_email, job_type, statement_type
order by jobs desc
