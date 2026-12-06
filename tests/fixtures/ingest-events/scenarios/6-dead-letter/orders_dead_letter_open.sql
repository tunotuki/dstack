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
