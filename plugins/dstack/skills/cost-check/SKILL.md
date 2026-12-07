---
name: cost-check
description: "Estimate the bytes a query or model build will scan with the engine's dry run before it runs, gate it on the project's scan budget, and after it runs compare the actual bytes with the estimate and explain every gap. Use before running or scheduling a query on a large table, for a model change that alters a filter, join, or partitioning, when a bill or a job's bytes surprise someone, or for /cost-check."
---

# Cost check

Price the scan before it runs, and explain the number after (the **price-the-scan** principle skill). Work in bytes. Prices change and depend on the contract, so this skill does not convert bytes to money. When the user wants money, give the bytes and point at the current price list.

## Before the run

1. **Get the SQL that will run.** For a dbt model, compile it (`dbt compile --select <model>`) and take the select from `target/compiled/`. An incremental model's merge reads what its incremental branch selects, so dry-run that branch too.
2. **Dry-run it.** On BigQuery, `bq query --use_legacy_sql=false --dry_run '<sql>'` or a job with `dryRun: true` returns the bytes the query will process, and costs nothing. See [bigquery.md](references/bigquery.md). On an engine with no dry run, say so, and size the scan from the table's storage metadata and the filters instead. Label that number a guess. DuckDB has no dry run: `explain` shows the files the scan will read (`Scanning Files: 1/10` on hive-partitioned Parquet) and an estimated row count, without running the query, but no bytes. `explain analyze` runs the query and reports `Total Files Read` and `Data Read`, so its number is an actual, not an estimate.
3. **Read the number against the query.** Name the partition and cluster filters that limit it and the columns it reads. Say what it would read with the partition filter removed. A scan near the full table for a query that needs a few days of data means the filter does not prune. Fix the filter before running.
4. **Gate it on the budget.** The budget is the first that exists of the user's statement for this task, `maximum_bytes_billed` in the dbt profile, and a `scan budget:` line in the repository's `CLAUDE.md`. With none of them, ask once, and write the answer to that `CLAUDE.md` line. A query whose estimate is over budget does not run without the user's word. A scheduled query pays its scan on every run, so compare the scan per run times runs per month against the budget.

## After the run

5. **Collect the actuals.** For a dbt build on BigQuery, `target/run_results.json` holds `adapter_response.bytes_processed` and `bytes_billed` per node (dbt-bigquery 1.12.4 source). For other jobs, read `total_bytes_processed`, `total_bytes_billed`, and `cache_hit` from `INFORMATION_SCHEMA.JOBS` with [bigquery-actuals.sql](references/bigquery-actuals.sql). To find which jobs to read when you have no job ids, rank the window's bytes billed per user and statement with [top-consumers.sql](references/top-consumers.sql). On dbt-duckdb, `adapter_response` holds no bytes, only the message, code, and rows affected; rerun the query under `explain analyze` to measure it.
6. **Compare.** Put the estimates and actuals into [compare-estimate.sql](references/compare-estimate.sql) with a tolerance (0.1 is a fair start) and run it. Every label lands in one class:

| result | meaning | explain it by |
| --- | --- | --- |
| `as_estimated` | Within tolerance. | Nothing to explain. |
| `below_estimate` | Read less than estimated. | On a clustered table, the dry run is an upper bound and block pruning happens at run time (BigQuery cost best practices). Confirm the cluster filter is what saved it. A query on `INFORMATION_SCHEMA.JOBS` itself also dry-runs high (the JOBS view page, and measured; see bigquery.md). |
| `above_estimate` | Read more than estimated. | The table grew between the dry run and the run, a view or script statement the dry run did not expand, or a different SQL ran than the one you dry-ran. Find which, with the job's SQL. |
| `cache_hit` | The result came from cache and read nothing. | The run says nothing about the query's cost. Rerun with the cache off to measure it. |
| `bytes_unknown` | The estimate or the actual has no bytes, so the run cannot be compared. | On BigQuery, `total_bytes_processed` is empty for a job that read a table with a row-level access policy, and its dry run returns no number either; a running job has no bytes yet (INFORMATION_SCHEMA.JOBS reference, and run in a sandbox). A dry run that returned no number is the same. Say the number is missing; do not count the label as matching. |
| `not_run` | Estimated, never ran, or its job was not found. | Check the label or the job id. |
| `not_estimated` | Ran without a dry run. | Dry-run it now, so the next run has an estimate. |

`billed_over_processed` is the bytes billed beyond those processed. On on-demand pricing BigQuery bills at least 10 MB per table referenced and per query, rounded up to the MB (BigQuery pricing page). A large value on a small query is that minimum, not a leak.

## Reply

Give each query's estimate, actual, class, and the explanation with its evidence: the filter that pruned, the partition count read, the job id. Name anything you could not measure, such as an engine with no dry run.
