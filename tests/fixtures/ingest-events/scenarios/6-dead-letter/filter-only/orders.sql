{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id') }}

select
  order_id,
  status,
  try_cast(amount as integer) as amount,
  try_cast(updated_at as timestamp) as updated_at,
  _loaded_at
from {{ source('raw', 'orders_landed') }}
where order_id is not null
  and try_cast(amount as integer) >= 0
  and try_cast(updated_at as timestamp) is not null
  and status in ('placed', 'shipped', 'cancelled', 'refunded')
{% if is_incremental() %}
  and _loaded_at >= (select max(_loaded_at) from {{ this }})
{% endif %}
