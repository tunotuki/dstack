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
