-- Bytes billed today by one principal, against a daily budget: a cost guard
-- the production watch runs on a schedule. BigQuery only, because it reads
-- INFORMATION_SCHEMA.JOBS. Fill `region` with the jobs' region in lowercase
-- (us, eu, asia-northeast1), `principal` with the email the pipeline's jobs
-- run as, and `daily_budget_bytes` with the bytes the pipeline may bill in
-- one day.
-- Returns one row, also on a day with no jobs. ok is 1 when today's billed
-- bytes are at most the budget. Today starts at 00:00 UTC; a custom quota's
-- day starts at midnight Pacific time, so the two days differ by hours.
-- A script's child jobs are billed inside the parent SCRIPT job, so the
-- parent is left out to count each byte once.
-- Reading other principals' jobs needs bigquery.jobs.listAll on the project.
select
  current_date() as day,
  count(*) as jobs,
  coalesce(sum(total_bytes_billed), 0) as bytes_billed,
  {{daily_budget_bytes}} as daily_budget_bytes,
  case when coalesce(sum(total_bytes_billed), 0) <= {{daily_budget_bytes}} then 1 else 0 end as ok
from `region-{{region}}`.INFORMATION_SCHEMA.JOBS
where creation_time >= timestamp(current_date())
  and user_email = '{{principal}}'
  and job_type = 'QUERY'
  and (statement_type is null or statement_type != 'SCRIPT')
