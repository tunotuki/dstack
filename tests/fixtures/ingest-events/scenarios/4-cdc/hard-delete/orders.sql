{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='order_id',
    post_hook="delete from {{ this }} where is_deleted"
) }}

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
