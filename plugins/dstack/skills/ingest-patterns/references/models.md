# Models

The models `tests/dbt/ingest_scenarios.py` runs, as the scenarios ran them. Each reads a raw table that a loader writes; `_loaded_at` is when the loader wrote the row. Replace the source, the key, and the columns with yours, and keep the structure.

## Latest row per key, from a full-row feed

Every change to an order lands as the whole row, at least once, and a file can be re-sent days later. The batch is read by load time, so a late row is read whatever its `updated_at`. It is ranked so that two versions in one delivery leave one row per key, and joined to the stored rows so that a re-sent older version is dropped. On equal `updated_at` the later load wins, the same order the ranking uses, so the incremental build equals a rebuild.

```sql
{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id') }}

with batch as (
  select order_id, status, amount, updated_at, _loaded_at
  from {{ source('raw', 'orders') }}
  {% if is_incremental() %}
  where _loaded_at >= (select max(_loaded_at) from {{ this }})
  {% endif %}
),

latest as (
  select *
  from (
    select
      *,
      row_number() over (partition by order_id order by updated_at desc, _loaded_at desc) as version_rank
    from batch
  ) as ranked
  where version_rank = 1
)

select latest.order_id, latest.status, latest.amount, latest.updated_at, latest._loaded_at
from latest
{% if is_incremental() %}
left join {{ this }} as current_rows on current_rows.order_id = latest.order_id
where current_rows.order_id is null
  or latest.updated_at > current_rows.updated_at
  or (latest.updated_at = current_rows.updated_at and latest._loaded_at > current_rows._loaded_at)
{% endif %}
```

If two rows of one key can share both `updated_at` and `_loaded_at`, add a column the loader makes unique (file name and row number) as the last tiebreaker, in the ranking and in the join condition. Without it, which of the two is kept is undefined (not run here).

## Late rows: lookback on the event time

Rereads the last three days of event dates on every run. A row later than three days is missed; find it with [compare-periods.sql](compare-periods.sql).

```sql
{{ config(materialized='incremental', incremental_strategy='merge', unique_key='event_id') }}

select event_id, event_date, amount, _loaded_at
from {{ source('raw', 'events') }}
{% if is_incremental() %}
where event_date >= (select {{ dbt.dateadd('day', -3, 'max(event_date)') }} from {{ this }})
{% endif %}
```

## Late rows: filter on the load time

Reads every row the loader wrote since the newest one in the table, whatever its event date.

```sql
{{ config(materialized='incremental', incremental_strategy='merge', unique_key='event_id') }}

select event_id, event_date, amount, _loaded_at
from {{ source('raw', 'events') }}
{% if is_incremental() %}
where _loaded_at >= (select max(_loaded_at) from {{ this }})
{% endif %}
```

## Microbatch, for bounded backfills

Each batch is one day of `event_date`. The source declares `event_time: event_date` in its `config`, so dbt filters it to the batch. `begin` is where a first build starts; a backfill passes `--event-time-start` and `--event-time-end`.

```sql
{{ config(
    materialized='incremental',
    incremental_strategy='microbatch',
    event_time='event_date',
    batch_size='day',
    begin='2026-03-01',
    lookback=3,
    full_refresh=false
) }}

select event_id, event_date, amount, _loaded_at
from {{ source('raw', 'events') }}
```

## Change feed with tombstones

The batch keeps the newest change per key by the commit sequence, drops a change no newer than the stored row, and keeps a delete as a row with `is_deleted`.

```sql
{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id') }}

with batch as (
  select order_id, op, status, amount, change_seq, _loaded_at
  from {{ source('raw', 'order_changes') }}
  {% if is_incremental() %}
  where _loaded_at >= (select max(_loaded_at) from {{ this }})
  {% endif %}
),

latest as (
  select *
  from (
    select *, row_number() over (partition by order_id order by change_seq desc) as change_rank
    from batch
  ) as ranked
  where change_rank = 1
)

select
  latest.order_id,
  latest.op = 'D' as is_deleted,
  latest.status,
  latest.amount,
  latest.change_seq,
  latest._loaded_at
from latest
{% if is_incremental() %}
left join {{ this }} as current_rows on current_rows.order_id = latest.order_id
where current_rows.order_id is null or latest.change_seq > current_rows.change_seq
{% endif %}
```

Readers use a view without the tombstones:

```sql
{{ config(materialized='view') }}

select order_id, status, amount
from {{ ref('orders') }}
where not is_deleted
```

## on_schema_change

An incremental model that stops when its columns change. The scenario adds `coupon_code` to the select and runs it with each setting. Its filter is kept short to show only the setting; a real full-row model uses the filter and the stored-row check of the first model above.

```sql
{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='order_id',
    on_schema_change='fail'
) }}

select order_id, status, amount, coupon_code, updated_at
from {{ source('raw', 'orders') }}
{% if is_incremental() %}
where updated_at >= (select max(updated_at) from {{ this }})
{% endif %}
```
