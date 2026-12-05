-- Who read one BigQuery table from one project, and how often, over the last
-- days. INFORMATION_SCHEMA.JOBS holds only the jobs run in the project you
-- query it in (resource scope Project level), in one region. A reader that
-- runs its jobs in another project, such as a BI tool's project or another
-- team's, is not here. Run this in each project that might read the table,
-- with {{run_project}} set to that project, or replace the FROM view with
-- `region-{{region}}`.INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION for every project
-- in the organization (needs bigquery.jobs.listAll on the organization; that
-- view has no query column, so drop sample_query).
-- Fill in the region (such as us), the days to look back (at most 180, the
-- view's retention), and the project, dataset, and table of the table you change.
-- Cache hits do not record their referenced tables, so a reader served from
-- cache in the window is missing. This query unnests referenced_tables only.
-- A reader that goes through a view lists the view in referenced_logical_views
-- (JOBS reference); whether the view's base tables also appear in
-- referenced_tables is not stated there and was not checked, so a reader of a
-- view over the table may be missing. To find such readers, run this with the
-- view as {{table}} after replacing referenced_tables with
-- referenced_logical_views. That variant was not run.
-- The columns follow the INFORMATION_SCHEMA.JOBS reference
-- (https://docs.cloud.google.com/bigquery/docs/information-schema-jobs). Not run
-- by dstack's tests; ran on BigQuery on 2026-12-05 in a sandbox project with
-- {{run_project}} set to that project. The JOBS_BY_ORGANIZATION form was not run:
-- the sandbox had no organization permission. Querying the view across the
-- project needs bigquery.jobs.listAll. Pass the file to bq on standard input:
-- bq reads an argument that starts with - as a flag.
select
  jobs.project_id as run_project,
  user_email,
  job_type,
  statement_type,
  count(*) as jobs,
  max(creation_time) as last_read,
  any_value(query) as sample_query
from `{{run_project}}`.`region-{{region}}`.INFORMATION_SCHEMA.JOBS as jobs,
  unnest(jobs.referenced_tables) as referenced
where creation_time >= timestamp_sub(current_timestamp(), interval {{days}} day)
  and referenced.project_id = '{{project}}'
  and referenced.dataset_id = '{{dataset}}'
  and referenced.table_id = '{{table}}'
  and (statement_type is null or statement_type <> 'SCRIPT')
group by run_project, user_email, job_type, statement_type
order by jobs desc
