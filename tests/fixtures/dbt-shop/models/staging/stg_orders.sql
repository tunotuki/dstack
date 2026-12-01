select
  order_id,
  customer_id,
  cast(ordered_at as date) as order_date,
  status,
  shipping_fee
from {{ ref('raw_orders') }}
