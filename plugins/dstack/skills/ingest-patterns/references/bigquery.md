# BigQuery

Nothing on this page ran on BigQuery. Each statement names the page it comes from, read on 2026-12-05. Run the patterns on a sandbox dataset before relying on them, and say in the reply which ones you ran.

## Strategies

- dbt-bigquery supports `merge` (the default), `insert_overwrite`, and `microbatch`. It has no `append` or `delete+insert` ([incremental strategy](https://docs.getdbt.com/docs/build/incremental-strategy), [BigQuery configurations](https://docs.getdbt.com/reference/resource-configs/bigquery-configs#merge-behavior-incremental-models)).
- `merge` requires `unique_key`, and scans the source tables in the model and the destination table ([BigQuery configurations](https://docs.getdbt.com/reference/resource-configs/bigquery-configs)). A `MERGE` with an `UPDATE` or `DELETE` clause is billed on demand for the bytes the statement reads plus the size of the table or partitions it updates ([DML reference](https://cloud.google.com/bigquery/docs/reference/standard-sql/dml-syntax)). `incremental_predicates` adds conditions on `DBT_INTERNAL_DEST` to limit the destination scan ([incremental strategy](https://docs.getdbt.com/docs/build/incremental-strategy)).
- `insert_overwrite` requires `partition_by` and replaces whole partitions. dbt finds the partitions to replace from the batch ("dynamic", the default) or from a `partitions` list you give ("static", cheaper). With dynamic partitions the model can read `_dbt_max_partition`, a BigQuery scripting variable holding the destination's newest partition. `copy_partitions: true` replaces partitions with the copy table API instead of a `MERGE` ([BigQuery configurations](https://docs.getdbt.com/reference/resource-configs/bigquery-configs)).
- `microbatch` on BigQuery runs as `insert_overwrite` and requires `partition_by` ([microbatch](https://docs.getdbt.com/docs/build/incremental-microbatch)).

## The filter and partition pruning

BigQuery prunes partitions only for a filter with constant values, so a filter whose bound comes from a subquery does not reduce the scan ([BigQuery configurations](https://docs.getdbt.com/reference/resource-configs/bigquery-configs)). The filters in [models.md](models.md) take their bound from `select max(...) from {{ this }}`, so on a partitioned BigQuery source they read every partition. Use static partitions, `_dbt_max_partition`, or a bound computed before the query, and confirm the bytes with a dry run (the **cost-check** skill).

`require_partition_filter: true` makes every query on the model, including other dbt models and tests, fail without a partition filter ([BigQuery configurations](https://docs.getdbt.com/reference/resource-configs/bigquery-configs)).

## Duplicates

- A `MERGE` whose matched clause updates or deletes fails at run time when two source rows match one target row: `UPDATE/MERGE must match at most one source row for each target row` ([DML reference](https://cloud.google.com/bigquery/docs/reference/standard-sql/dml-syntax)). The ranked batch in [models.md](models.md) avoids it.
- Streaming with an `insertId` gets best-effort de-duplication for up to one minute, which Google says not to rely on to prevent duplicates ([Storage Write API (REST)](https://cloud.google.com/bigquery/docs/streaming-data-into-bigquery)). The Storage Write API's default stream is at-least-once ([Storage Write API](https://cloud.google.com/bigquery/docs/write-api)). Rank to the latest row per key in the models either way.

## Change data capture ingestion

BigQuery can apply a change feed itself, without a dbt model ([CDC ingestion](https://cloud.google.com/bigquery/docs/change-data-capture)):

- Rows are written through the Storage Write API's default stream with the pseudocolumn `_CHANGE_TYPE` set to `UPSERT` or `DELETE`. The destination table needs a primary key (up to 16 columns).
- Without `_CHANGE_SEQUENCE_NUMBER`, two changes to one key are ordered by the time BigQuery ingested them. Set `_CHANGE_SEQUENCE_NUMBER` (a hexadecimal string in up to four `/`-separated sections) when the order of arrival is not the order of commits.
- `max_staleness` lets queries read the table as of the last background apply. A query outside that window merges pending changes at run time, and such a query scans the whole table, without partition pruning.

The same three rules apply as in the skill: order by the sequence, reject stale changes, and keep deletes until no older change can arrive.

## on_schema_change

`on_schema_change` tracks only top-level columns, so adding, removing, or changing a nested column on BigQuery does not trigger it. `sync_all_columns` on BigQuery needs a full table scan to change a column's type ([incremental models](https://docs.getdbt.com/docs/build/incremental-models)).
