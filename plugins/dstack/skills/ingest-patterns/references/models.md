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

## Dead letter: the checking view

Reads the landing table, where every column is text. It keeps the original text, parses the values, and names the first rule a row breaks. The rules sit here and nowhere else. `try_cast` is DuckDB's; BigQuery's is `safe_cast` (see [bigquery.md](bigquery.md)).

```sql
{{ config(materialized='view') }}

-- Every landed row, once, with the first rule it breaks. Both the clean model
-- and the dead-letter model read this view, so the rules are written once.
with parsed as (
  select
    order_id,
    status,
    amount,
    updated_at,
    _loaded_at,
    try_cast(amount as integer) as amount_value,
    try_cast(updated_at as timestamp) as updated_at_value
  from {{ source('raw', 'orders_landed') }}
)

select
  md5(concat_ws('|', coalesce(order_id, '<null>'), coalesce(status, '<null>'), coalesce(amount, '<null>'), coalesce(updated_at, '<null>'))) as record_id,
  order_id,
  status,
  amount,
  updated_at,
  _loaded_at,
  amount_value,
  updated_at_value,
  case
    when order_id is null or order_id = '' then 'order_id is missing'
    when updated_at_value is null then 'updated_at is not a timestamp'
    when amount_value is null then 'amount is not an integer'
    when amount_value < 0 then 'amount is negative'
    when status is null or status not in ('placed', 'shipped', 'cancelled', 'refunded') then 'status is not allowed'
  end as reject_reason
from parsed
```

## Dead letter: the clean model

The ranked model from the first section, reading only the rows without a reason.

```sql
{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id') }}

with batch as (
  select order_id, status, amount_value as amount, updated_at_value as updated_at, _loaded_at
  from {{ ref('stg_orders_checked') }}
  where reject_reason is null
  {% if is_incremental() %}
    and _loaded_at >= (select coalesce(max(_loaded_at), timestamp '1900-01-01') from {{ this }})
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

## Dead letter: the dead-letter model

Append-only. The `coalesce` keeps the filter working while the table is empty, and the join to `{{ this }}` makes a rerun add nothing.

```sql
{{ config(materialized='incremental', incremental_strategy='append') }}

-- Append-only: an entry is never updated. The anti-join makes a rerun a no-op,
-- and coalesce keeps the filter working while the table is still empty.
with rejected as (
  select
    md5(record_id || '|' || cast(_loaded_at as varchar)) as dead_letter_id,
    record_id,
    order_id,
    status,
    amount,
    updated_at,
    _loaded_at,
    reject_reason
  from {{ ref('stg_orders_checked') }}
  where reject_reason is not null
  {% if is_incremental() %}
    and _loaded_at >= (select coalesce(max(_loaded_at), timestamp '1900-01-01') from {{ this }})
  {% endif %}
),

once as (
  select *, row_number() over (partition by dead_letter_id order by order_id) as copy_rank
  from rejected
)

select
  once.dead_letter_id,
  once.record_id,
  once.order_id,
  once.status,
  once.amount,
  once.updated_at,
  once._loaded_at,
  once.reject_reason,
  current_timestamp as failed_at
from once
{% if is_incremental() %}
left join {{ this }} as kept on kept.dead_letter_id = once.dead_letter_id
where kept.dead_letter_id is null and once.copy_rank = 1
{% else %}
where once.copy_rank = 1
{% endif %}
```

## Dead letter: the open entries

One row per record that nothing has resolved. `dead_letter_discards` holds a person's decision: the `record_id`, the reason, and the time.

```sql
{{ config(materialized='view') }}

-- One row per quarantined record that nothing has resolved yet. A record is
-- resolved when a later load of the same content, or of the same key, passed
-- every rule, or when a person wrote it into dead_letter_discards. attempts
-- counts how often the same content was quarantined.
with attempts as (
  select
    *,
    row_number() over (partition by record_id order by _loaded_at desc) as attempt_rank,
    count(*) over (partition by record_id) as attempts
  from {{ ref('orders_dead_letter') }}
),

newest as (
  select * from attempts where attempt_rank = 1
)

select
  newest.record_id,
  newest.order_id,
  newest.status,
  newest.amount,
  newest.updated_at,
  newest.reject_reason,
  newest._loaded_at,
  newest.failed_at,
  newest.attempts
from newest
where not exists (
  select 1 from {{ source('raw', 'dead_letter_discards') }} as discarded
  where discarded.record_id = newest.record_id
)
and not exists (
  select 1
  from {{ ref('stg_orders_checked') }} as later
  where later.reject_reason is null
    and later._loaded_at > newest._loaded_at
    and (later.record_id = newest.record_id or later.order_id = newest.order_id)
)
```

## Replay the open entries of one reason

Run it after the cause is fixed. It writes the originals into the landing table again with a new load time, so the clean model reads them as a new delivery. `{{loaded_at}}` is the time of the replay and `{{reason}}` is one `reject_reason`.

```sql
insert into raw.orders_landed (order_id, status, amount, updated_at, _loaded_at)
select order_id, status, amount, updated_at, timestamp '{{loaded_at}}'
from dev.orders_dead_letter_open
where reject_reason = '{{reason}}'
```

## Dead-letter budget

A dbt singular test, in `tests/`. It returns a row for each limit that is broken.

```sql
-- Returns a row for each limit that is broken: the share of rows the newest
-- delivery sent to the dead letter, and the number of entries still open.
with newest as (
  select max(_loaded_at) as loaded_at from {{ ref('stg_orders_checked') }}
),

delivery as (
  select
    count(*) as received,
    sum(case when reject_reason is not null then 1 else 0 end) as rejected
  from {{ ref('stg_orders_checked') }}
  where _loaded_at = (select loaded_at from newest)
),

open_entries as (
  select count(*) as n from {{ ref('orders_dead_letter_open') }}
)

select 'newest delivery over the share limit' as breach, rejected as observed, received as of_total
from delivery
where rejected > {{ var('dead_letter_max_share', 0.25) }} * received

union all

select 'open entries over the cap' as breach, n as observed, {{ var('dead_letter_max_open', 50) }} as of_total
from open_entries
where n > {{ var('dead_letter_max_open', 50) }}
```
