---
name: modeling-conventions
description: "Lay out a dbt project so every model has one obvious place and one obvious job: the staging, intermediate, and marts layers with what each may do and read, a type 2 dimension with a dbt snapshot and the test that no key has two current rows, the partition column, granularity, clustering, and require_partition_filter on BigQuery, conformed dimensions that every mart shares, and a minimum standard for model and column descriptions, with a checker for layers, dimensions, and descriptions. Use when starting a dbt project or a new mart, when adding a model and unsure which layer it belongs to, when a dimension must keep history, before partitioning a BigQuery table, when two marts disagree on what a customer is, when dbt docs is empty, or for /modeling-conventions."
---

# Modeling conventions

A junior engineer who opens an empty `models/` folder invents a layout, and the next one invents another. This skill fixes the layout and the habits that are expensive to change later: which layer a piece of logic goes in, how a dimension keeps its history, how a large table is partitioned, how marts share one definition of a customer, and what every model and column must say about itself.

Behavior marked *measured* ran on dbt Core 1.12.7 with dbt-duckdb 1.11.1 in `tests/dbt/model_scenarios.py`, on the `tests/fixtures/model-shop` fixture, and the quoted output is what that run printed. BigQuery behavior is in [references/bigquery.md](references/bigquery.md), each statement marked with whether it ran on BigQuery.

Record a convention you pick that a later reader could question (the partition column, the history type of a dimension, a departure from the layers below) as a decision record (**data-modeling-docs**).

## 1. Layers

Each model sits in a folder that names its layer, and the folder decides what it may do and read:

| layer | folder and name | does | may read | builds |
| --- | --- | --- | --- | --- |
| staging | `models/staging/<source>/stg_<source>__<entity>s` | one model per source table: rename, cast, convert units, categorize. No joins, no aggregation | sources, seeds, snapshots, base models | views |
| staging, base | `models/staging/<source>/base/base_<source>__<entity>s` | combines source tables that only make sense together (a table and its deletes table), for the one staging model that reads it | sources, seeds, snapshots | views |
| intermediate | `models/intermediate/int_<entity>s__<verb>` | joins, reshaping, and logic several marts reuse; never read by people | staging, intermediate | views or ephemeral |
| marts | `models/marts/<area>/` named by the entity (`fct_orders`, `dim_customers`, `revenue_by_segment`) | one entity or event per row at a declared grain; what readers and dashboards read | staging, intermediate, marts | tables or incremental |
| snapshots | `snapshots/snap_<source>__<entity>s` | type 2 history of a source table (section 2) | sources, seeds, ephemeral staging | snapshot tables |

The rules a reviewer can check:

- Only staging models and snapshots read `source()`. A mart that reads a source skips the renames and casts every other model relies on.
- A staging model reads one source table. When two must be combined before anything can use them (a table and its deletes table), do it in a `base_` model under the staging folder, read it from the staging model, and say so in the description. Only staging models read base models. *Measured*: with `base_shop__customers` reading the source and `stg_shop__customers` reading it, both built and the checker reported 0 findings; a mart that read the base model was reported as `LAYER model.model_shop.customer_countries (marts) reads model.model_shop.base_shop__customers (base)`.
- Readers read marts only. Grant access on the marts' datasets, not on staging (**data-protection**).
- A mart reads other marts when it changes the grain (customers summarizing orders). Two marts that build the same concept for two teams are one mart with two names; see section 4.
- Set the materialization per folder in `dbt_project.yml` (`staging: +materialized: view`, `marts: +materialized: table`), so a new model gets its layer's default. *Measured*: `stg_shop__orders` and `int_orders__segment_at_order` built as `VIEW`, and `fct_orders` and `dim_customers` as `BASE TABLE`.

dbt enforces none of this. *Measured*: a mart reading a source, a staging model reading another staging model, an intermediate model reading a snapshot, a model outside every layer folder, and a staging model without the `stg_` prefix each built with `dbt build --select` (exit 0), and `dbt docs generate` exited 0. Check the layout with [references/check_conventions.py](references/check_conventions.py), which reads `target/manifest.json` and `target/catalog.json`:

```bash
dbt build && dbt docs generate
python check_conventions.py .
```

It prints one line per finding and exits 0 when there is none, 1 when there are findings, and 2 when an artifact is missing, is not valid JSON, or the catalog is empty. It checks the project's own models, snapshots, and sources, not those of installed packages. *Measured*: a model from a local package (`dbt deps`), outside every layer folder and without a description, was skipped, and the check exited 0. *Measured*, one variant at a time on the fixture:

- `LAYER model.model_shop.revenue_by_segment (marts) reads source.model_shop.shop.orders (source)`
- `LAYER model.model_shop.stg_shop__orders (staging) reads model.model_shop.stg_shop__customers (staging)`
- `LAYER model.model_shop.int_orders__segment_at_order (intermediate) reads snapshot.model_shop.snap_shop__customers (snapshot)`
- `NO_LAYER model.model_shop.order_counts is not under staging/, intermediate/, or marts/`
- `NAMING model.model_shop.shop_order_ids is in staging and does not start with stg_ or base_`

Run it in CI after `dbt docs generate`, next to the build (**data-delivery**). An existing project that does not pass is moved one model at a time, each with **schema-diff** and **lineage-impact**, not renamed in one pull request.

## 2. Keep history: a type 2 dimension

Decide per dimension whether reports must show an attribute as it was when a fact happened, or as it is now; **requirements-grill** asks, and the answer is a decision record. If as it was, keep a type 2 history; once a source row is overwritten, the old value is gone, and no backfill brings it back.

**The snapshot.** Snapshot the source table, not a staging model, so the history does not change when staging logic does. Configure it in YAML ([dbt snapshots](https://docs.getdbt.com/docs/build/snapshots), dbt 1.9 and later):

```yaml
snapshots:
  - name: snap_shop__customers
    relation: source('shop', 'customers')
    config:
      schema: snapshots
      unique_key: customer_id
      strategy: timestamp
      updated_at: updated_at
      hard_deletes: invalidate
```

- **`strategy: timestamp`** when the source has an `updated_at` that moves on every change. The new version's `dbt_valid_from` and the old one's `dbt_valid_to` are the source's `updated_at`. *Measured*: c1 moved from smb to enterprise with `updated_at` 2026-11-02 09:00; the snapshot held two versions, the first ending at `2026-11-02 09:00:00`, where the second started.
- **A change that does not move `updated_at` is missed.** *Measured*: c3's country changed from us to ca with `updated_at` unchanged; the timestamp snapshot kept one version with country `us`, while the source said `CA`. When the source's `updated_at` cannot be trusted, use `strategy: check` with the columns that matter in `check_cols`. *Measured*: a check snapshot recorded the move to ca, but its version was valid from the time the snapshot ran, not from when the country changed, because the check strategy uses the run's timestamp when no `updated_at` is configured.
- **Only the states a run sees exist.** *Measured*: c2 went smb to mid at 09:00 and mid to enterprise at 15:00, both between two runs; the snapshot held smb and enterprise, and mid never appeared. Run the snapshot at least as often as the attribute changes in a way reports care about, or load the source's change feed instead (**ingest-patterns**, change data capture).
- **`hard_deletes: invalidate`** closes a deleted key's last version; the default, `ignore`, leaves it current forever. *Measured*: after c4 was deleted from the source, the `invalidate` snapshot closed c4's version, with `dbt_valid_to` the time the snapshot ran, and an `ignore` snapshot kept c4 current. (`new_record` adds a row with `dbt_is_deleted`, per the dbt page; not run here.)
- **Test the source's key before the snapshot.** A source that sends a key twice gives that key two current rows. *Measured*: with c1 sent twice, `dbt snapshot` alone exited 0 and left two current rows for c1 (`mid` and `smb`). With `unique` and `not_null` on the source column, `dbt build` ran the source test first, it failed (`source_unique_shop_customers_customer_id`), the snapshot was skipped, and the build exited 1. Run snapshots through `dbt build`, not a bare `dbt snapshot`. *Ran on BigQuery*: an existing key sent twice made `dbt snapshot` fail (`UPDATE/MERGE must match at most one source row for each target row`), but a new key sent twice was inserted twice, the run exited 0, and the key had two current rows.
- **Check the history itself** with [references/scd2-checks.sql](references/scd2-checks.sql): it returns one row per key with more than one current row, and per pair of a key's versions whose ranges overlap. Fill it as a dbt singular test (the fixture's `tests/assert_snap_shop__customers_scd2.sql` is the filled template), with `{{ ref('snap_shop__customers') }}` as the history. *Measured*: no row after each day's changes; after the duplicate above, `more than one current row` and `overlapping ranges` for c1. It ran unedited on BigQuery too, and reported the new key sent twice.
- A snapshot cannot be rebuilt: dbt ignores `--full-refresh` for it, per the dbt page. Keep it in its own schema, back it up like a source, and never drop it to "fix" it.

**The models on top.** A staging model renames the snapshot's columns (`dbt_valid_from as valid_from`, `dbt_valid_to as valid_to`, `dbt_valid_to is null as is_current`), and a mart exposes it as `dim_<entity>_history`. A fact takes the version valid when it happened:

```sql
left join history
    on history.customer_id = orders.customer_id
    and orders.ordered_at >= history.valid_from
    and (history.valid_to is null or orders.ordered_at < history.valid_to)
```

*Measured*: o10 was placed while c1 was smb and o20 after c1 became enterprise. Joined this way, `revenue_by_segment` gave smb 300; joined to the current dimension instead, smb 200 and enterprise 600: the current join restated last month's revenue by this month's segments. Put the attribute as of the fact on the fact (`segment_at_order`) and name it so.

**The current dimension** is the latest version of every key from the history, deleted keys included with an `is_deleted` flag, not the current source table. *Measured*: built from the current source, `dim_customers` lost c4 after the delete, and `dbt build` exited 1 on the `relationships` tests from `fct_orders` and `dim_customers_history` to it (`FAIL 1`); built from the history, c4 stayed as `is_deleted = true, is_reportable = false` and every test passed.

## 3. Partition and cluster a BigQuery table

Partition a table when queries filter on one date column, the table is large enough that scans cost money (**cost-check**), or you need partition-level operations (expiration, overwriting one day). BigQuery partitions on one column only, and the choice is fixed at creation: changing it means rebuilding the table ([partitioned tables](https://cloud.google.com/bigquery/docs/partitioned-tables)).

**The column.** Partition on the date readers filter on, usually the event's date (`ordered_at`, `event_date`), not the load time. An incremental model that reads its source by load time still writes a table readers filter by event date (**ingest-patterns** covers both filters). Before choosing, run [references/partition-profile.sql](references/partition-profile.sql) on each candidate: it returns the row count, rows with no date (they land in the `__NULL__` partition), days and months (the partition count at each granularity), the busiest day, and rows before 1960-01-01 or after 2159-12-31 (they land in `__UNPARTITIONED__`). *Measured* on a feed with a null and a 1900 timestamp: `null_rows` 1, `out_of_range_rows` 1, `days` 3, `months` 3.

**The granularity**, per the BigQuery page:

- Day is the default and fits data spread over many dates and added continuously.
- Month (or year) when each day holds little data but the table spans a wide range, or when updates touch more than about 500 dates; cluster on the partition column too.
- Hour only for high volume over a short range (under about six months).
- A table has at most 10,000 partitions; partitions under about 10 GB add metadata, and the page suggests clustering instead. Divide the table's bytes by `days` from the profile. *Ran on BigQuery*: 400 days of events made 400 partitions by day and 14 by month in `INFORMATION_SCHEMA.PARTITIONS`, and `partition-profile.sql` ran unedited on the same events (`days` 400, `months` 14).

**Clustering.** Cluster on the columns queries filter or join on most, in that order, up to four ([clustered tables](https://cloud.google.com/bigquery/docs/clustered-tables)). Tables or partitions under 64 MB gain little, and a clustered table's cost shows only after the query runs; partitioning is what gives a dry-run estimate.

**`require_partition_filter`.** Set it on large fact tables that people query by hand, so a query without a date filter is refused instead of billed (`Cannot query over table ... without a filter over column(s) 'event_date' that can be used for partition elimination`). Everything that reads the table then needs a filter on the partition column, dbt included. *Ran on BigQuery* (each run in [references/bigquery.md](references/bigquery.md)):

- a generic dbt test fails with that error, and passes once it has a `where` config on the partition column (`config: where: "event_date >= '2000-01-01'"`);
- a downstream model that reads the table without a date filter fails to build;
- an `is_incremental()` filter that reads `select max(event_date) from {{ this }}` fails on the model's second run, because that subquery has no partition filter. Use a fixed lookback instead (`where event_date >= date_sub(current_date(), interval 3 day)`), or filter the subquery's partition column too (not run);
- an incremental `merge` is **not** refused: the second run succeeded and read the whole destination (5.4 MiB of a 5.4 MiB table). The setting does not protect a merge's cost. Add `incremental_predicates` on the destination's partition column: with `["DBT_INTERNAL_DEST.event_date >= '2026-01-01'"]`, a literal covering 35 of 400 days, the same merge read 3.0 MiB and kept every row. In a real model the bound is relative to today (`date_sub(current_date(), interval 30 day)`; not run). A predicate narrower than the days the new rows can update inserts duplicates instead of updating (**ingest-patterns**, late rows).

**Filters that prune.** *Ran on BigQuery*, dry runs on a day-partitioned table of 400 days: a constant filter on one day read 1,200 bytes of 480,000 (1/400), and `date_trunc(event_date, month) = '2025-06-01'` read one month (36,000). Refused under `require_partition_filter`: a filter on another column alone, the partition filter `OR`-ed with another column, `format_date('%Y-%m', event_date) = '2025-06'`, and `event_date = (select max(event_date) from ...)`. The functions that keep pruning are listed on [querying partitioned tables](https://cloud.google.com/bigquery/docs/querying-partitioned-tables); a filter not on that list, or computed by a subquery, does not count. Dry-run a query on a partitioned table and read the bytes before you run it.

In dbt-bigquery:

```sql
{{ config(
    materialized='table',
    partition_by={'field': 'event_date', 'data_type': 'date', 'granularity': 'day'},
    cluster_by=['customer_id'],
    require_partition_filter=true
) }}
```

## 4. Conformed dimensions

One entity, one dimension. `dim_customers` lives in `models/marts/core/`, carries the definitions every mart shares (who is a test account, who counts as a reportable customer), and every mart that needs a customer attribute joins it. A mart that rebuilds the customer from staging gets its own definition, and its numbers drift from everyone else's.

- Mark each shared dimension in its YAML with `config: meta: {conformed: true, entity: [shop.customers]}`. `entity` names the source tables (`<source>.<table>`) or seeds the entity comes from; the checker uses it to tell a mart that rebuilds the dimension from one that only reads another entity the dimension also uses.
- Put the flag a report filters on in the dimension (`is_reportable`), not a `where` clause copied into each mart.
- Test every fact's key against it with `relationships`, so a fact whose customer is missing fails the build (section 2 shows one).
- Describe the shared key once in a doc block and reuse it with `{{ doc('customer_id') }}` (section 5).

*Measured*: `customers_by_segment` rebuilt from `stg_shop__customers` built and passed its tests, and counted 5 customers against the dimension's 4, with the test account c5 back in enterprise. [references/check_conventions.py](references/check_conventions.py) reports any mart that is not a shared dimension and reads a staging model built from the same source as one: `BYPASSES_DIMENSION model.model_shop.customers_by_segment reads model.model_shop.stg_shop__customers, built from the same source as the conformed model.model_shop.dim_customers, model.model_shop.dim_customers_history: read the dimension instead`. It still did when `stg_shop__customers` was ephemeral.

The check is limited to the entity's sources. *Measured*: with `first_order_at` added to `dim_customers` from `stg_shop__orders`, and a `daily_revenue` mart reading `stg_shop__orders`, the check reported 0 findings: orders are not the customer entity. A conformed dimension without `entity` is reported (`NO_ENTITY model.model_shop.dim_customers is conformed but its meta has no entity`), and so is a name it is not built from (`ENTITY_NOT_UPSTREAM model.model_shop.dim_customers declares entity shop.customer, which it is not built from`), so a typo cannot switch the check off.

A team that truly needs a different concept (tax revenue as reported to the authority) gets a model with a different name and a different glossary term (**data-modeling-docs**), not `finance_customers` beside `marketing_customers`.

## 5. Describe every model and column

The minimum, checked by [references/check_conventions.py](references/check_conventions.py):

- every source table, model, and snapshot has a `description`;
- a model's description starts by stating its grain: "One row per order, ..." (the check looks for `one row per`);
- every column the warehouse built for a model or a snapshot has a description, apart from the columns dbt adds to snapshots (`dbt_valid_from` and the rest are exempt on snapshots only; a model's column with the same name needs a description, *measured*: `UNDESCRIBED_COLUMN model.model_shop.fct_orders.dbt_valid_from`).

A useful column description says what the value means in business words, its unit (yen, seconds), its time zone, and what null means ("null while it is current"). Do not repeat the column name. A key that appears in many models is described once in a `{% docs %}` block in a `.md` file under `models/`, and each YAML uses `description: "{{ doc('customer_id') }}"`. *Measured*: the doc block's text was resolved into `target/manifest.json` for `fct_orders.customer_id`.

*Measured*, on the fixture after `dbt docs generate`: every model, snapshot, and source was described, as was every declared column (12 models and snapshots, counting the run's two comparison snapshots, and 2 sources), and the check reported 0 findings. Then, one at a time:

- a model without a description: `UNDESCRIBED_MODEL model.model_shop.customers_by_segment`;
- a description without its grain: `NO_GRAIN model.model_shop.revenue_by_segment: the description does not say "one row per ..."`;
- a column added in SQL without YAML: the build exited 0, the manifest did not list `tax` and the catalog did, and the check printed `UNDESCRIBED_COLUMN model.model_shop.fct_orders.tax`;
- a model declared but not built: `NOT_IN_CATALOG`; an empty catalog exited 2 with `EMPTY_CATALOG`, a truncated one exited 2 with `INVALID_JSON`, and a missing one exited 2 with `MISSING`.

On BigQuery, set `+persist_docs: {relation: true, columns: true}` for marts in `dbt_project.yml`, so the descriptions reach the tables people browse in the console. *Ran on BigQuery*: with it, `bq show` listed the model's and every column's description from the YAML; the same YAML on a model without it left the table and its columns without a description (see [references/bigquery.md](references/bigquery.md)).

## 6. Hand over

The project follows the conventions when:

- [ ] every model is under `staging/`, `intermediate/`, or `marts/` with its layer's prefix, and `check_conventions.py` exits 0 in CI after `dbt docs generate`;
- [ ] each dimension that must keep history has a snapshot on the source with a tested source key, `hard_deletes` set, and `scd2-checks.sql` as a singular test, and facts join it at the time of the fact;
- [ ] each large BigQuery table has a partition column chosen with `partition-profile.sql`, a granularity, clustering, and `require_partition_filter` where people query it, its tests, downstream models, and incremental filters work with that filter, and its incremental `merge` has `incremental_predicates`;
- [ ] each entity has one dimension marked `conformed: true` with its `entity`, and every fact's key has a `relationships` test to it;
- [ ] every model states its grain, every column is described, and shared keys use doc blocks;
- [ ] the partition column, history type, and any departure from these layers are recorded as decisions.
