---
name: ingest-patterns
description: "Build an incremental load that survives reruns, duplicates, late rows, deletes, and source schema changes: pick the dbt incremental strategy, write the is_incremental() filter with a lookback or on the load time, keep the latest row per key, apply a change feed with tombstones ordered by its sequence, set on_schema_change, quarantine rows that cannot load in a dead-letter table and replay them once fixed, find the days a load missed with compare-periods.sql, and backfill them in bounded batches with a done-partitions log. Use when writing or changing an incremental model or a load from a source system, when a table holds duplicates, misses late rows, or keeps deleted rows, when one bad row stops a load or is dropped without a trace, before a backfill, or for /ingest-patterns."
---

# Ingest patterns

The principle skills say what a load must guarantee: **rerun-safely**, **backfill-on-purpose**, **contract-the-schema**, and **state-the-freshness**. This skill is how to build it with dbt incremental models, and how to check each guarantee with a query.

**Where this skill starts.** It starts at the raw table: a table the loader wrote and this skill reads. How the data left the source, which extraction pattern fits, what the loader keeps between runs, and what the raw layer records about each delivery (receipts, extraction evidence, missing and repeated deliveries) belong to the **source-landing** skill, and its checks run before the model here is built. A hole in the raw table cannot be fixed by any filter in this skill.

Every behavior marked *measured* ran on dbt Core 1.12.7 with dbt-duckdb 1.11.1 in `tests/dbt/ingest_scenarios.py`, on synthetic feeds, and the quoted output is what that run printed. The models are in [models.md](references/models.md). BigQuery statements come from Google's and dbt's documentation and are in [bigquery.md](references/bigquery.md); none of them ran on BigQuery.

## Before writing the model

If the raw table has no receipts per delivery, or nobody can say how the source is extracted, stop and use the **source-landing** skill first. The five facts below are read from the raw table that skill sets up.

Write down five facts about the source. Each one decides a step below.

| fact | example | decides |
| --- | --- | --- |
| **Key**: what names one row of the target | `order_id` | `unique_key`, the de-duplication partition |
| **Order column**: what says which version of a key is newer | a change sequence, else an update time | the de-duplication order |
| **Load column**: when the loader wrote the row | `_loaded_at` | the incremental filter |
| **Delete signal**: how a delete reaches you | an `op` column, a deleted flag, or nothing | tombstones, or a periodic full extract to compare against |
| **Lateness**: how long after its event time a row can arrive | the largest load time minus event time in the source so far | the lookback window, how long tombstones stay |

Never order versions by arrival. Two changes to one key can arrive in the opposite order of their commits.

If the table is small enough to rebuild on every run within its cost and time budget, materialize it as a `table` and stop here. A full rebuild has no filter to miss rows, no batch to hold duplicates, and no schema drift to ignore. Make it incremental when the rebuild costs too much.

## Pick the strategy

| the source gives | strategy | note |
| --- | --- | --- |
| Rows that change, with a key | `merge` with `unique_key` | Updates the key's row, inserts a new key. dbt-bigquery's default. |
| The same, where `merge` is not supported | `delete+insert` with `unique_key` | Deletes the batch's keys, then inserts them. |
| Whole periods recomputed together (a day of events, a daily aggregate) | `microbatch` on a reliable event time, or `insert_overwrite` on BigQuery | Replaces each period wholesale, so a rerun of a period is safe. DuckDB has no `insert_overwrite`; dbt-duckdb's `microbatch` deletes and inserts each batch. |
| A change feed with operations and a sequence | `merge` with tombstones | See "Apply a change feed" below. |
| Rows that never change and are never re-sent | `append` | Only when a duplicate is impossible or harmless, and the model says why. A rerun of `append` adds the batch again. |

dbt-duckdb 1.11.1 accepts `append`, `delete+insert`, `merge`, and `microbatch` (its `valid_incremental_strategies`). dbt-bigquery accepts `merge`, `insert_overwrite`, and `microbatch` (dbt's incremental strategy page).

## Write the filter

`is_incremental()` is true only when the table exists, the run has no `--full-refresh`, and the model is materialized `incremental` (dbt's incremental models page). The model must be valid SQL both ways, and the run without the filter, the first run or a rebuild, must give the same table as the incremental runs.

- **Filter on the load column when the source has one**: `where _loaded_at >= (select max(_loaded_at) from {{ this }})`. A row that arrives late carries a late load time, so it is read. *Measured*: this model caught a row nine days late that the lookback below missed. A re-sent file carries a late load time too, so a full-row feed also needs the stored-row check in "Keep the latest row per key".
- **Filter on the event time only with a lookback** at least as long as the lateness: `where event_date >= (select {{ dbt.dateadd('day', -3, 'max(event_date)') }} from {{ this }})`. A row later than the window is missed without an error. *Measured*: with no lookback, a row three days late was missed; with three days, it landed, and a row nine days late was missed.
- **Use `>=`, not `>`, and only with a key.** `>=` rereads the rows at the newest value, which catches a row that arrived later with the same timestamp. `merge` and `delete+insert` make the reread harmless. `append` writes it again. *Measured*: an `append` model with a `>=` filter, rerun with no new data, appended `o3` a second time and failed its `unique` test:

  ```
  FAIL 1 unique_orders_order_id
  ```

Then prove the incremental build equals a rebuild. Build the model incrementally over several deliveries, build it again from scratch into another schema (a second target, or `--full-refresh` on a copy), and compare the two with sql-unslop's [same-result.sql](../sql-unslop/references/same-result.sql). *Measured*: a `merge` model with no de-duplication passed its rerun, but its rebuild held one row the incremental build did not, an older version of `o1`:

```
before_rows  after_rows  rows_only_in_before  rows_only_in_after  ok
4            5           0                    1                   0
```

To test the incremental branch's logic on fixed rows, override `is_incremental` in a dbt unit test (test-first-data's [dbt.md](../test-first-data/references/dbt.md)).

## Keep the latest row per key

`merge` resolves a key against the target, not inside the batch. *Measured*: a key new in the batch and delivered twice was inserted twice, and the `unique` test failed. On DuckDB a plain `MERGE` with two source rows for one existing target row updated it from one of them without an error. BigQuery fails such a `MERGE` with `UPDATE/MERGE must match at most one source row for each target row` (BigQuery DML reference).

So rank the batch and keep the first row per key, ordered by the order column with a tiebreaker (sql-unslop rule 15):

```sql
row_number() over (partition by order_id order by updated_at desc, _loaded_at desc) as version_rank
```

and `where version_rank = 1`. Do not use `DISTINCT`: two versions of a key differ in some column, so `DISTINCT` keeps both. The first run reads the whole history through the same ranking, which is why the ranked model's incremental build equals its rebuild (*measured*: `ok` 1, 5 rows each, every order at its latest version).

Ranking fixes the batch, not the batch against the table. A full-row feed (every change sent as the whole row, at least once) needs two more rules, each a defect *measured* when broken:

1. **Filter on the load column, not on the order column.** Filtered on `updated_at` with no lookback, the model missed `o6`, a new order whose update time was older than the newest one in the table when it arrived. The rebuild held it.
2. **Join the batch to `{{ this }}` on the key, and keep a row only when it is newer than the stored row**, by the same order as the ranking: a greater order column, or an equal one with a later load. Filtered on the load column without this check, a re-sent file rolled `o1` back to `placed` after it had shipped, and the incremental build no longer equaled the rebuild.

With both, the incremental build equals its rebuild after a re-sent file and after a late new key (*measured*: `ok` 1 for each). The model is the first one in [models.md](references/models.md). The check compares only with the stored row, so the table must keep the order column and the load column.

When several models read the same raw feed, de-duplicate once in a staging model (the **define-once** principle skill), and still rank inside each incremental model's batch.

## Apply a change feed

A change feed (CDC) sends one row per insert, update, and delete, with the source database's commit sequence. Three rules, each a defect *measured* on the same ten changes when broken:

1. **Order by the sequence, never by arrival.** Two updates to `o3` arrived in reverse order. Ranked by arrival, the model kept the older one (`packed 310` instead of `shipped 330`).
2. **Drop a change older than the target's row.** An update committed before the last delivery arrived a day late. Without the check it overwrote `o1` with a stale value (`placed 120` instead of `shipped 100`). Join the batch to `{{ this }}` and keep a row only when its sequence is greater than the stored one.
3. **Keep a delete as a tombstone.** Store `is_deleted` with the delete's sequence, and give readers a view that filters it out. A hard delete (a post-hook that removes the row) forgets the sequence, so a late update to `o2`, committed before its delete, brought `o2` back as `placed 210`.

With all three, the readers' view equals the source table after every change applied in commit order, and the incremental build equals its rebuild (*measured*). The model is the tombstone model in [models.md](references/models.md).

A tombstone must stay at least as long as the lateness, because it is what rejects a stale change for a deleted key. Purge older tombstones on a schedule, never in the model run.

## Find the rows a load missed

[compare-periods.sql](references/compare-periods.sql) compares the keys of a source and a target per period and returns one row per period with `missing_rows`, `extra_rows`, `repeated_rows`, and `ok`. The failing periods are the backfill window. *Measured* on the lookback model after four deliveries, with a row nine days late (first two periods shown):

```
period      source_keys  target_rows  missing_rows  extra_rows  repeated_rows  ok
2026-03-01  2            1            1             0           0              0
2026-03-02  2            2            0             0           0              1
```

Run it over a window longer than the lookback, so it reaches the rows the filter no longer reads, and add it to the pipeline's checks (the **quality-watch** skill). Fill the source side after its de-duplication, so a re-sent row counts once. No rows at all means the window holds no data on either side, which is a failure, not a pass.

## Quarantine rows that cannot load (dead letter)

A row that cannot be parsed, or breaks a rule the table depends on, must neither stop the load nor vanish. Keep it, with the reason, in a **dead-letter table**, and let the rest of the delivery load. Three loads, *measured* on the same two deliveries of an order feed whose columns land as text: 3 good rows, then 15 rows, 12 good and 3 bad (an amount of `12x`, a status `returned` that the rules do not list, and a row with no `order_id`):

| the model | second delivery | after it |
| --- | --- | --- |
| `cast(amount as integer)` in the model | exit 1: `Conversion Error: Could not convert string '12x' to INT32 when casting from source column amount` | none of the 12 good rows loaded, `o1` still `placed`, and the next run failed the same way |
| `try_cast` plus a `where` that drops the bad rows | exit 0, 14 keys | the 3 bad rows are in no table, and nothing says they existed |
| quarantine, below | exit 0, 14 keys | the same 14 keys, and 3 entries, each with its reason |

### What goes to the dead letter, and what does not

Quarantine a row when **the row is what is wrong, and it will fail every time**: a value that does not parse, a missing key, a value outside the allowed set or range.

Do not quarantine:

- **A failure that is not about the row**: a timeout, a quota error, a lock, a permission, a lost connection. Fail the run and rerun it; a rerun is safe by the **rerun-safely** principle. Quarantining healthy rows for an outage leaves the table incomplete with nothing wrong in the data. (Design rule, not run.)
- **A delivery that is wrong as a whole**: a column changed type or went missing, so every row fails. That is a schema change (`on_schema_change`, the **schema-diff** skill, the **contract-the-schema** principle). The budget below is what notices it.
- **Rows that are valid but unwanted**: a duplicate or an older version. Ranking and the stored-row check handle those.
- **A row waiting for a row it refers to** that has not arrived yet. Time usually fixes it. Quarantine it only when the wait passes the lateness you wrote down in the five facts. (Design rule, not run.)

### Shape

Land the feed with every column as text (the raw layer's other columns, `_delivery_id` and the rest, are in the **source-landing** skill's section 4), so a bad value reaches the warehouse and can be kept as it came. One view holds the rules, so the clean model and the dead-letter model cannot disagree (the **define-once** principle). It keeps the original text, adds the parsed values, and names the **first** rule a row breaks:

- `record_id`: a hash of the original text, so the same content is the same record on every attempt.
- the original columns, unchanged, and `_loaded_at`.
- `reject_reason`: null for a row that passes.

The dead-letter table keeps, per entry: `dead_letter_id` (the record and the load it arrived in), `record_id`, the original columns, `_loaded_at`, `reject_reason`, and `failed_at`, the time the pipeline quarantined it. It is append-only: an entry is never updated, and the view of what is still open is derived from it. The models are in [models.md](references/models.md): the checking view, the clean model (the ranked, stored-row-checked model from above, reading only rows without a reason), the dead-letter model, and the open view.

*Measured*: the 3 bad rows were quarantined with their original values and reasons (`o4` `amount is not an integer`, `o5` `status is not allowed`, and the row with no key `order_id is missing`), every entry carried `failed_at`, a rerun added no entry and left every `failed_at` as it was, and the clean table and the dead-letter table each equaled a full refresh.

One defect *measured* when broken. The dead-letter table is empty after the first delivery, so `select max(_loaded_at) from {{ this }}` is null, and `_loaded_at >= null` keeps no row: with that filter the 3 bad rows of the second delivery were in no table, and the run exited 0. The model uses `coalesce(max(_loaded_at), timestamp '1900-01-01')`. The clean model has the same filter and the same defect, also *measured*: when the first delivery was all bad rows, `orders` was empty, and with `max()` alone a later good delivery exited 0 and still left `orders` empty. It uses the same `coalesce`.

### Reprocess

An entry is **open** until something resolves it. The open view lists one row per record, with `attempts`, and drops a record when a later load of the same content or of the same key passed every rule, or when a person wrote it into a discards table. Work through the open entries by reason:

1. **Our rule was wrong** (`returned` is a real status): change the rule in the checking view. *Measured*: a rule fix alone changed nothing. `o5` stayed out of the table and stayed open, because the clean model reads only rows loaded since its newest one, and its delivery was older.
2. **Replay**: write the quarantined originals into the landing table again with a new load time, for one reason at a time (the replay statement in [models.md](references/models.md#replay-the-open-entries-of-one-reason)). The rows take the normal path: the same checks, ranking, and stored-row check as any delivery. *Measured*: after the fix, replaying `status is not allowed` put `o5` in the table as `returned 500`, left no new entry, and closed it. A replay changes the landing table only by appending.
3. **The producer sends a corrected row**: it loads as any row does. *Measured*: `o4` resent with amount `400` landed, and its entry closed by the key.
4. **Nothing can fix it** (the row with no key): write its `record_id` and the reason into the discards table. It leaves the open view and stays in the dead-letter table. *Measured*: the open view then held 0 entries and the table still held the row.

Replay only after the cause is fixed. *Measured*: replaying `amount is not an integer` with nothing fixed added an attempt, not an entry to the open list (`o4` at 2 attempts, still 2 open entries, not 3), and failed the budget below, because the whole replay delivery was rejected. A replay that trips the budget says the fix did not work.

Limits (read from the models; not run):

- An entry closes on any later row of the same key that passes the rules, so a resend of an old version (new `_loaded_at`, old `updated_at`) closes it too. The open view does not check that `orders` took the row.
- The dead-letter table is append-only and its filter starts from `coalesce`, so emptying it or deleting its newest `_loaded_at` makes the bad rows still in landing come back with a new `failed_at`. Purge only after the same rows have expired from landing.
- `--full-refresh` rebuilds the table and sets every `failed_at` again, so the original failure times are lost.

### Watch the count, and set a limit

The `dead_letter_budget` test ([models.md](references/models.md#dead-letter-budget)) returns a row for each limit that is broken, so `dbt build` exits 1:

- **Share**: the newest delivery sent more than a set share of its rows to the dead letter. Pick the limit from the largest share your normal deliveries show, plus a margin; the scenario uses 0.25 on a normal 3 of 15.
- **Cap**: more entries are open than the cap. A cap is for triage: a growing open list is work nobody is doing. Raising it is not a fix.

*Measured*: with the cap set to 2, the 3 open entries failed the build (`FAIL 1 dead_letter_budget`, `Got 1 result, configured to fail if != 0`), and a delivery of 5 rows that all failed the rules failed it at the default share (the test returned 5 rejected of 5 received). In both, the entries were already written, and in the second the clean table still held the 16 keys it held before, so the load is not what stops. The failing build is the alert.

A share breach is almost never 5 bad rows. It means the producer or a rule changed. Do not replay. Find the change (the **schema-diff** skill on the landing table), fix the rule or have the producer resend, then replay the reason. The share is measured per `_loaded_at`; if the loader writes one delivery under several load times, group by a delivery id instead (not run).

The dead-letter table holds raw rows, so it holds whatever the feed holds. Classify it, set its retention, and include it in erasure with the **data-protection** skill; purge resolved and discarded entries on a schedule, never in the model run.

## Set on_schema_change

Set `on_schema_change: fail` on every incremental model, in `dbt_project.yml` (`+on_schema_change: fail`) or the model's config. When the model's columns change, an incremental run then stops with:

```
The source and target schemas on this incremental model are out of sync!
```

and changes nothing (*measured*, exit 1). The default, `ignore`, depends on the strategy. *Measured* on dbt-duckdb, after adding a column to the model: with `delete+insert` the run exited 0, loaded the batch, and dropped the new column without a word; with `merge` it failed with

```
Binder Error: Table "orders" does not have a column with name "coupon_code"
```

dbt's documentation describes `ignore` as the silent case. Do not rely on either.

When the change is intended, run it as an expand step (the **expand-then-contract** principle skill): switch the model to `append_new_columns` for the run that adds the column, or rebuild it with `--full-refresh`. `append_new_columns` fills the new column only for rows written from then on. *Measured*: rows written before the change held null. Backfill them when readers need the value. `sync_all_columns` also removes and retypes columns, which breaks readers; run the **schema-diff** skill first.

## Backfill

A backfill rewrites a bounded window of history on purpose (the **backfill-on-purpose** principle skill). For a microbatch model:

1. **Set the window**: the first and last failing period from compare-periods, or the periods the change affects.
2. **Price it**: rows per period in the source; on BigQuery the dry-run bytes (the **cost-check** skill).
3. **Open the log** before the first batch, at `docs/backfills/<model>-<first period>.md`:

   ```
   | period | command | source_keys | target_rows | ok | checked_at |
   | --- | --- | --- | --- | --- | --- |
   ```

4. **Run one period**: `dbt run --select <model> --event-time-start 2026-03-01 --event-time-end 2026-03-02`. Run compare-periods for it, and write its row in the log. *Measured*: this command ran exactly the batch for 2026-03-01 (`batch_results` in `target/run_results.json`), and that day then matched while 2026-03-09 stayed missing.
5. **Run the rest in bounded commands**, a week or a month each, and log each period after its check. If the run stops, the log says which periods are done and verified.
6. **Rebuild the readers** for the same window: `--select <model>+` with the same flags.

Facts that change the plan:

- A microbatch model's `lookback` counts back from the current time, not from the newest data (dbt's microbatch page). *Measured*: a plain run built only batches near today, and two late March rows stayed missing until the backfill. A late row older than the lookback always needs a backfill.
- `--event-time-start` and `--event-time-end` go together, in UTC (dbt's microbatch page).
- Set `full_refresh: false` on a microbatch model, as dbt recommends. *Measured*: with it, `dbt run --full-refresh` ran the plain batches instead of rebuilding the table.
- dbt documents `dbt retry` to rerun only the failed batches. It did not run here.

For a model that is not microbatch, the tested backfill is a rebuild (`dbt run --select <model> --full-refresh`), which equals the incremental build when the checks above pass. Use it when the table is small enough; otherwise make the model microbatch before the backfill.

## Final response

- The five source facts, and the strategy and filter they led to.
- For a dead letter: the rules, the open entries by reason before and after, and the limits chosen.
- The rebuild comparison's row (same-result) and the compare-periods rows that failed, before and after.
- For a backfill, the log path and the periods done.
- What did not run: anything on BigQuery, and any claim you took from documentation.
