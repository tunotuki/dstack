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

## Dead letter

Nothing here ran on BigQuery. The models in [models.md](models.md) ran on DuckDB; these are the changes to make them BigQuery SQL and the BigQuery and Google Cloud features that do the same work on a different path.

Changes to the SQL (from the pages named):

- `try_cast(x as integer)` becomes `safe_cast(x as int64)`. `SAFE_CAST` returns `NULL` where `CAST` fails with a runtime error, so the rules see a null and name the reason ([conversion functions](https://cloud.google.com/bigquery/docs/reference/standard-sql/conversion_functions)).
- `md5` returns 16 bytes, so write the hash as `to_hex(md5(...))` ([hash functions](https://cloud.google.com/bigquery/docs/reference/standard-sql/hash_functions)), over `array_to_string([coalesce(order_id, '<null>'), ...], '|')` in place of `concat_ws`.
- The dead-letter model uses `append`, which dbt-bigquery does not accept (see Strategies above). Use `merge` with `unique_key='dead_letter_id'`, and keep the `left join {{ this }}` check. A reread of the newest load would otherwise rewrite `failed_at`. dbt's `merge_exclude_columns` option is meant to leave a column out of the update ([incremental strategy](https://docs.getdbt.com/docs/build/incremental-strategy)); the reviewer found it on that page, but whether dbt-bigquery's merge honors it was not run here. Confirm it with a dry run on your dbt-bigquery version.
- `current_timestamp` becomes `current_timestamp()`, `varchar` becomes `string`, and the scan of the landing table in the view and the open view reads every partition. Partition the landing table on its load time and bound the view, as in "The filter and partition pruning".

Features that move rows aside before they reach a table (from Google's pages; the first two do not keep a bad row in a BigQuery table; Pub/Sub keeps it in a topic, Dataflow in a table):

- **Load jobs**: `maxBadRecords` is the number of bad records BigQuery can ignore. The default is 0, which requires every record to be valid, and it applies to CSV and newline-delimited JSON only ([Job, `JobConfigurationLoad`](https://cloud.google.com/bigquery/docs/reference/rest/v2/Job#JobConfigurationLoad)). The page says the records are ignored, not where they go, so keep the source file, or load every column as `STRING` and quarantine with the models above.
- **Pub/Sub BigQuery subscription**: a message with an improperly formatted field is not written to BigQuery. The message is negatively acknowledged and re-sent, and after enough failures it moves to the dead-letter topic if one is set on the subscription. That message carries the attribute `CloudPubSubDeadLetterSourceDeliveryErrorMessage` with the reason. With a dead-letter topic attached, Pub/Sub does not back off on schema compatibility errors ([BigQuery subscriptions](https://cloud.google.com/pubsub/docs/bigquery)). The dead-letter topic is where the quarantined messages sit; to replay them, publish them to the original topic after the cause is fixed.
- **Dataflow Pub/Sub to BigQuery templates** take `outputDeadletterTable`, the BigQuery table for messages that fail to reach the output table, as `PROJECT_ID:DATASET_NAME.TABLE_NAME` ([Pub/Sub to BigQuery template](https://cloud.google.com/dataflow/docs/guides/templates/provided/pubsub-to-bigquery)). Read the page for the columns of that table before you build the replay on it; they are not set by this skill.

What carries over from the skill depends on the path (from the pages above; none of it was run):

- **`maxBadRecords`**: neither the budget nor the replay. The page says the records are ignored, so nothing is kept to count or replay. Reload from the source file.
- **Pub/Sub dead-letter topic**: the replay is republishing to the original topic. The open view, the attempts count and the budget over a table do not apply, because the rows are messages in a topic, not entries in a table. Monitor the subscription and the dead-letter topic instead.
- **Dataflow `outputDeadletterTable`**: the rows are in a BigQuery table, but they do not pass through the checking view, so its reasons, the open view and the budget test do not read them unless you model that table the same way. Replay means writing the rows to the landing table once the cause is fixed.
- **SQL quarantine (the models in this skill)**: the budget, the open view and the replay apply as written, with the changes listed above.
