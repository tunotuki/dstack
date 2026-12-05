# BigQuery commands for cost-check

Read in the BigQuery and dbt documentation and in dbt-bigquery's source. Ran on BigQuery on 2026-12-05, on synthetic data in a personal sandbox project, with BigQuery CLI 2.1.42 (Google Cloud SDK 594.0.1), dbt-core 1.12.7, and dbt-bigquery 1.12.4. dstack's own tests do not run against BigQuery. Each finding below that came from that run says what it measured.

## Dry run

```bash
bq query --use_legacy_sql=false --dry_run 'select order_id, order_total from `proj.mart.fct_orders` where order_date >= "2026-03-01"'
```

To run a reference `.sql` file, pass it on standard input: `bq query --use_legacy_sql=false --dry_run < bigquery-actuals.sql`, and the same without `--dry_run` to run it. Each file opens with a `--` comment, and `bq` reads an argument that starts with `-` as a flag (`FATAL Flags parsing error: Unknown command line flag`), even after `--`.

A dry run validates the query and returns the bytes it will process. It uses no slots and costs nothing (https://docs.cloud.google.com/bigquery/docs/running-queries#dry-run). In the API, set `dryRun: true` on the query job and read `totalBytesProcessed`. In the Python client, `QueryJobConfig(dry_run=True, use_query_cache=False)` and `total_bytes_processed`.

Where the estimate is not the bill:

- For a clustered table the estimate is an upper bound. Block pruning on cluster filters happens at run time, so the actual can be far lower (https://docs.cloud.google.com/bigquery/docs/best-practices-costs). In the sandbox, a filter on the cluster column of a 2-million-row table was estimated at 32 MB and read 1 MB.
- A dry run of a query on `INFORMATION_SCHEMA.JOBS` counts only the `creation_time` partition filter, not the clustering filters, so it reads high (the JOBS view page). In the sandbox, `bigquery-actuals.sql` dry-ran at 1.8 MB and read 85 KB (billed 20 MB). An earlier run in the same project reported 0 bytes for both, so do not expect the gap on a project with few jobs.
- On-demand billing rounds up to the MB, with a minimum of 10 MB per table referenced and per query (https://cloud.google.com/bigquery/pricing). A query that read 800 bytes of one table billed 10 MB, and one that read two small tables billed 20 MB.
- A dry run of a query on a table with a row-level access policy returns no byte count, and neither does the run (the job's statistics and `INFORMATION_SCHEMA.JOBS` both leave `total_bytes_processed` and `total_bytes_billed` empty).

## Hard limit

`bq query --maximum_bytes_billed=<bytes>` fails a query whose estimate is over the limit, without a charge. For dbt, `maximum_bytes_billed` in the BigQuery profile does the same for every query dbt runs (dbt's BigQuery setup page). The limit uses the same estimate, so a clustered query can fail the limit even when its real scan would fit. In the sandbox, the clustered query above failed a 16 MB limit (`Query exceeded limit for bytes billed: 16000000. 32505856 or higher required.`) although it reads 1 MB. A job failed by the limit shows no bytes billed in `INFORMATION_SCHEMA.JOBS`. With dbt, the same failure ends the command with `bytesBilledLimitExceeded` and exit code 2.

## Actuals from dbt

dbt-bigquery records each query job's statistics in `target/run_results.json` under `adapter_response`: `bytes_processed`, `bytes_billed`, `slot_ms`, and `job_id` (dbt-bigquery 1.12.4, `connections.py`).

```bash
jq -r '.results[] | [.unique_id, .adapter_response.job_id, .adapter_response.bytes_processed, .adapter_response.bytes_billed] | @tsv' target/run_results.json
```

## Actuals from INFORMATION_SCHEMA.JOBS

[bigquery-actuals.sql](bigquery-actuals.sql) reads `total_bytes_processed`, `total_bytes_billed`, and `cache_hit` by job id. The view keeps 180 days of jobs. A multi-statement job (`statement_type = 'SCRIPT'`) summarizes its child jobs, so exclude `SCRIPT` rows when you sum over many jobs, or you count the children twice. The children have their own job ids (`script_job_<hash>_<n>`) and the script's job id in `parent_job_id`. `INFORMATION_SCHEMA.JOBS` needs `bigquery.jobs.listAll` on the project.
