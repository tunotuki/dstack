{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id') }}

with batch as (
  select order_id, status, amount, updated_at, _loaded_at
  from {{ source('raw', 'orders') }}
  {% if is_incremental() %}
  where _loaded_at >= (select max(_loaded_at) from {{ this }})
  {% endif %}
),

ranked as (
  select
    *,
    row_number() over (partition by order_id order by updated_at desc, _loaded_at desc) as version_rank
  from batch
)

select order_id, status, amount, updated_at, _loaded_at
from ranked
where version_rank = 1
