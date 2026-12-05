# BigQuery notes for pipeline-ops

Statements marked **ran** ran on BigQuery on 2026-12-05, on synthetic tables in a personal sandbox project, with BigQuery CLI 2.1.42 (Google Cloud SDK 594.0.1), dbt-core 1.12.7, dbt-bigquery 1.12.4, and google-cloud-bigquery 3.47.0, as a service account that owns only the datasets it creates. Statements marked **not run** come from the linked page alone. dstack's own tests do not run against BigQuery.

## Freshness of a source

- **ran** dbt's freshness from table metadata measures the last write to the table, not the load time in the rows. A table created a minute before, holding rows whose `_loaded_at` was 30 hours earlier, passed `dbt source freshness` without `loaded_at_field` (`max_loaded_at` was the creation time) and failed it with `loaded_at_field: _loaded_at` (`ERROR STALE`, exit 1). A loader that rewrites stale rows, or a job that truncates and reloads yesterday's file, looks fresh by metadata. Set `loaded_at_field` on every source a promise covers. Per [dbt's freshness page](https://docs.getdbt.com/reference/resource-configs/freshness), a `filter` keeps the freshness query on recent partitions.
- **ran** `age.sql` filled with `timestamp_diff(current_timestamp(), max(_loaded_at), minute)` as `age_minutes` failed a newest load 30 hours old (`age_minutes` 1800), passed one 10 minutes old, and failed an empty table.
- **ran** `<project>.<dataset>.INFORMATION_SCHEMA.PARTITIONS` is readable with access to the dataset alone, and gives each partition's `total_rows`, `total_logical_bytes`, and `last_modified_time`. Use `last_modified_time` to see which partitions a load touched, not as the freshness of the rows: it moves on any write.

## Volume and range checks

- **ran** `volume.sql` (an `order by ... limit` inside a CTE, and `avg` over the baseline) passed 48 rows against a 48-row average and failed 20 and 96, with the judged period `date_sub(current_date(), interval 1 day)`.
- **ran** `accepted-range.sql` failed one `-500` among valid amounts and counted a null in `null_values`, not in `out_of_range`.

## Error reasons for the retry policy

**ran** The job's `status.errorResult.reason`, read with `bq show --format=json -j <job id>`:

| failure | reason | message |
| --- | --- | --- |
| a query over `maximum_bytes_billed` | `bytesBilledLimitExceeded` | `Query exceeded limit for bytes billed: 1. 10485760 or higher required.` |
| bad SQL | `invalidQuery` | |
| a missing table | `notFound` | |
| a view the principal may not read | `accessDenied` | `User does not have permission to query table ...` |

**not run** Per [BigQuery's error messages page](https://cloud.google.com/bigquery/docs/error-messages), `backendError` and `internalError` are retried with exponential backoff, `jobRateLimitExceeded` and `jobBackendError` are retried with a new job id, and a custom quota fails with `quotaExceeded` whose message names the quota.

dbt-bigquery's retry, read from its source (`dbt/adapters/bigquery/retry.py` and `credentials.py`, dbt-bigquery 1.12.4, with google-cloud-bigquery 3.47.0 as the run installed it): `job_retries` defaults to 1 and retries only errors that google-cloud-bigquery's `_job_should_retry` (`google/cloud/bigquery/retry.py`) classes as retryable: the reasons `rateLimitExceeded`, `backendError`, `internalError`, and `badGateway`, connection errors, and the job reasons `jobBackendError`, `jobInternalError`, and `jobRateLimitExceeded`. google-cloud-bigquery 3.47.1 has the same lists. `job_execution_timeout_seconds` has no default in the profile, and the adapter then waits up to a day. `job_retry_deadline_seconds` bounds the retries as a whole.

**ran** With `job_execution_timeout_seconds: 1`, `dbt show` of a query that runs longer failed with exit 2 and `Job execution was cancelled: Job timed out after 1 sec`. The command took 33 seconds in all, so the profile's timeout bounds the query, not dbt's own start-up.

## Cost guards

- **ran** [`bytes-billed-today.sql`](bytes-billed-today.sql) returned one row for the service account's jobs that day, failed a budget of 0, and returned `jobs` 0 with `ok` 1 for a principal with no jobs. Reading other principals' jobs from `INFORMATION_SCHEMA.JOBS` needs `bigquery.jobs.listAll` on the project.
- **not run** [Custom quotas](https://cloud.google.com/bigquery/docs/custom-quotas): `QueryUsagePerDay` caps the project's bytes processed per day (200 TiB by default), and `QueryUsagePerUserPerDay` caps each user and service account (unlimited by default). A query past either fails with `quotaExceeded` and `Custom quota exceeded: Your usage exceeded the custom quota for QueryUsagePerUserPerDay, which is set by your administrator.` Set it on the Quotas page; it needs quota administration on the project.
- **not run** [Cloud Billing budgets](https://cloud.google.com/billing/docs/how-to/budgets) alert at the thresholds you set, by email or by Pub/Sub for a programmatic response, and do not stop spending. The first notification can take hours, and costs reach billing with a delay, so set the budget below what you can afford.
- **ran** A partitioned table with `partition_expiration_days = 30`: a row inserted into a partition 400 days old was not readable right after the insert, and `<dataset>.INFORMATION_SCHEMA.TABLE_OPTIONS` read the option back as 30.
- **ran** `alter table ... set options (partition_expiration_days = 30)` on a table holding a partition 400 days old: 2 rows before, 1 at once after. Setting or shortening an expiration on a production table deletes history readers may need; confirm with the owner and the readers first. [Managing partitioned tables](https://cloud.google.com/bigquery/docs/managing-partitioned-tables) says deletion is asynchronous, so the expired partition still counts toward table quotas for a while.
- **ran** `bq update --default_partition_expiration=2592000 <project>:<dataset>` set the dataset default to 30 days, and a partitioned table created afterwards carried `expirationMs` 2592000000. The default applies to tables created after it; existing tables keep their own setting.
- **ran** The project-level `` `region-<region>`.INFORMATION_SCHEMA.TABLE_STORAGE `` view failed with `accessDenied` for a principal that owns only its datasets. Per [the view's page](https://cloud.google.com/bigquery/docs/information-schema-table-storage) it needs `bigquery.tables.get` and `bigquery.tables.list` on the project (BigQuery Metadata Viewer), and storage changes from expiration can take a day to show. Per dataset, `INFORMATION_SCHEMA.PARTITIONS` gives `total_logical_bytes` with dataset access alone.

## What the sandbox runs did not cover

- A custom quota or a budget taking effect, which need administration this project's service account does not have.
- A transient error and dbt-bigquery retrying it: none occurred, and the sandbox cannot cause one on purpose.
- A watch on BigQuery through `dbt show` on a schedule. The checks ran as single queries; the scheduled watch ran only on DuckDB.
