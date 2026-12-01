-- One row per order. Amounts are integer minor units.
with orders as (
  select * from {{ ref('stg_orders') }}
),

order_lines as (
  select * from {{ ref('stg_order_lines') }}
)

select
  orders.order_id,
  orders.customer_id,
  orders.order_date,
  orders.status,
  cast(coalesce(sum(order_lines.quantity * order_lines.unit_price), 0) as bigint) as lines_amount,
  cast(sum(orders.shipping_fee) as bigint) as shipping_fee,
  cast(coalesce(sum(order_lines.quantity * order_lines.unit_price), 0) + sum(orders.shipping_fee) as bigint) as order_total
from orders
left join order_lines
  on orders.order_id = order_lines.order_id
group by orders.order_id, orders.customer_id, orders.order_date, orders.status
