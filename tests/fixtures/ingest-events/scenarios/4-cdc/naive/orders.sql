{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id') }}

with batch as (
  select order_id, status, amount, change_seq, _loaded_at
  from {{ source('raw', 'order_changes') }}
  {% if is_incremental() %}
  where _loaded_at >= (select max(_loaded_at) from {{ this }})
  {% endif %}
),

ranked as (
  select *, row_number() over (partition by order_id order by _loaded_at desc) as arrival_rank
  from batch
)

select order_id, status, amount, change_seq, _loaded_at
from ranked
where arrival_rank = 1
