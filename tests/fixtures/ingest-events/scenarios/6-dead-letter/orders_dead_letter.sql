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
