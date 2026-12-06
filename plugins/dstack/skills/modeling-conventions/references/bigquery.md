# BigQuery notes for modeling-conventions

Statements marked **ran** ran on BigQuery on 2026-12-06, on synthetic tables in a personal sandbox project, with BigQuery CLI 2.1.42, dbt-core 1.12.7, and dbt-bigquery 1.12.4, as one service account that owns the datasets it creates (run 47624075262 of the private verification harness, against dstack commit `e6d98c1`). The test table holds 400 days of events, 50 a day (20,000 rows), partitioned by `event_date` and clustered on `customer_id`. Statements marked **not run** come from the linked page alone. dstack's own tests do not run against BigQuery.

## Partitions and require_partition_filter

- **ran** With `require_partition_filter=true`, `select count(*)` without a filter failed: `Cannot query over table '<project>.<dataset>.fct_events' without a filter over column(s) 'event_date' that can be used for partition elimination`. With `where event_date = '2025-06-01'` it returned 50.
- **ran** Dry runs (`bq query --dry_run`): one day read 1,200 bytes, all days (`event_date >= '1900-01-01'`) 480,000, and `date_trunc(event_date, month) = '2025-06-01'` 36,000 (one month). Each of these was refused with the error above: `customer_id = 3`; `event_date = '2025-06-01' or customer_id = 3`; `format_date('%Y-%m', event_date) = '2025-06'`; `event_date = (select max(event_date) from <raw table>)`.
- **ran** The same 400 days made 400 partitions by day and 14 by month (`INFORMATION_SCHEMA.PARTITIONS`), and `partition-profile.sql` ran unedited on the raw events: `row_count` 20000, `days` 400, `months` 14, `null_rows` 0, `out_of_range_rows` 0.
- **ran** A `not_null` test on the table failed with the error above (exit 1); with `config: where: "event_date >= '2000-01-01'"` it passed.
- **ran** A downstream model, `select customer_id, count(*) from {{ ref('fct_events') }} group by 1`, failed to build with the error above.
- **ran** An incremental model with `unique_key`, `incremental_strategy: merge`, and `require_partition_filter` built, and its second run (300 new rows from the source) was **not** refused: dbt reported `MERGE (300.0 rows, 5.4 MiB processed)`, the whole destination. With `incremental_predicates=["DBT_INTERNAL_DEST.event_date >= '2026-01-01'"]` (35 of 400 days) the merge read 3.0 MiB and the table kept its 20,000 rows. `insert_overwrite` on the same model read 2.8 MiB.
- **ran** An incremental model whose `is_incremental()` filter is `where event_date > (select max(event_date) from {{ this }})` built once and failed on its second run with the error above, naming its own table.
- **not run** Clustering's block pruning: the test table is far below the 64 MB under which [clustered tables](https://cloud.google.com/bigquery/docs/clustered-tables) says clustering gains little. Hour and year granularity, integer-range partitioning, and the 10,000-partition limit are from [partitioned tables](https://cloud.google.com/bigquery/docs/partitioned-tables). Partition expiration ran in **pipeline-ops**' sandbox run.

## Snapshots

- **ran** A YAML snapshot (`strategy: timestamp`, `updated_at`) of a five-row customer table, run before and after one customer's segment changed with `updated_at` 2026-11-02 09:00: two versions, the first with `dbt_valid_to` `2026-11-02 09:00:00`, the second current from that time. `scd2-checks.sql` ran unedited on the snapshot and returned no row.
- **ran** The source then sent an existing key twice, both rows newer than its current version: `dbt snapshot` failed with `UPDATE/MERGE must match at most one source row for each target row` (exit 1), and the snapshot was unchanged. With that row removed and a new key sent twice, `dbt snapshot` exited 0, the new key had two current rows (`mid` and `smb`), and `scd2-checks.sql` reported it as `more than one current row`. On dbt-duckdb, the existing key sent twice did not fail either (SKILL.md section 2); test the source key before the snapshot on both.
- **not run** `hard_deletes` and the `check` strategy on BigQuery; they ran on dbt-duckdb only.

## Descriptions

- **ran** A table model with `persist_docs={'relation': true, 'columns': true}` and a YAML description for the model and each of its five columns: `bq show` returned the model's description and all five column descriptions as written. A second model with the same YAML and no `persist_docs` had no table description and no column description.
- **not run** `persist_docs` on views and on nested (`STRUCT`) columns: per [dbt's BigQuery configs](https://docs.getdbt.com/reference/resource-configs/bigquery-configs) and [persist_docs](https://docs.getdbt.com/reference/resource-configs/persist_docs), not tried here.
