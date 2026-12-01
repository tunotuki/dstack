# BigQuery commands for cost-check

Read in the BigQuery and dbt documentation and in dbt-bigquery's source. dstack's tests run none of it against BigQuery, so every command here is unverified.

## Dry run

```bash
bq query --use_legacy_sql=false --dry_run 'select order_id, order_total from `proj.mart.fct_orders` where order_date >= "2026-03-01"'
```

A dry run validates the query and returns the bytes it will process. It uses no slots and costs nothing (https://docs.cloud.google.com/bigquery/docs/running-queries#dry-run). In the API, set `dryRun: true` on the query job and read `totalBytesProcessed`. In the Python client, `QueryJobConfig(dry_run=True, use_query_cache=False)` and `total_bytes_processed`.

Where the estimate is not the bill:

- For a clustered table the estimate is an upper bound. Block pruning on cluster filters happens at run time, so the actual can be far lower (https://docs.cloud.google.com/bigquery/docs/best-practices-costs).
- A dry run of a query on `INFORMATION_SCHEMA.JOBS` counts only the `creation_time` partition filter, not the clustering filters, so it reads high (the JOBS view page).
- On-demand billing rounds up to the MB, with a minimum of 10 MB per table referenced and per query (https://cloud.google.com/bigquery/pricing).

## Hard limit

`bq query --maximum_bytes_billed=<bytes>` fails a query whose estimate is over the limit, without a charge. For dbt, `maximum_bytes_billed` in the BigQuery profile does the same for every query dbt runs (dbt's BigQuery setup page). The limit uses the same estimate, so a clustered query can fail the limit even when its real scan would fit.

## Actuals from dbt

dbt-bigquery records each query job's statistics in `target/run_results.json` under `adapter_response`: `bytes_processed`, `bytes_billed`, `slot_ms`, and `job_id` (dbt-bigquery 1.12.4, `connections.py`).

```bash
jq -r '.results[] | [.unique_id, .adapter_response.job_id, .adapter_response.bytes_processed, .adapter_response.bytes_billed] | @tsv' target/run_results.json
```

## Actuals from INFORMATION_SCHEMA.JOBS

[bigquery-actuals.sql](bigquery-actuals.sql) reads `total_bytes_processed`, `total_bytes_billed`, and `cache_hit` by job id. The view keeps 180 days of jobs. A multi-statement job (`statement_type = 'SCRIPT'`) summarizes its child jobs, so exclude `SCRIPT` rows when you sum over many jobs, or you count the children twice. `INFORMATION_SCHEMA.JOBS` needs `bigquery.jobs.listAll` on the project.
