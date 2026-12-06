{{ config(materialized='incremental', incremental_strategy='merge', unique_key='order_id') }}

select
  order_id,
  status,
  cast(amount as integer) as amount,
  cast(updated_at as timestamp) as updated_at,
  _loaded_at
from {{ source('raw', 'orders_landed') }}
{% if is_incremental() %}
where _loaded_at >= (select max(_loaded_at) from {{ this }})
{% endif %}
