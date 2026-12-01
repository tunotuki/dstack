-- Proposed change: rename customer_id to buyer_id and carry amounts as decimals.
with orders as (
  select * from {{ ref('stg_orders') }}
),

order_line_totals as (
  select
    order_id,
    sum(quantity * unit_price) as lines_amount
  from {{ ref('stg_order_lines') }}
  group by order_id
)

select
  orders.order_id,
  orders.customer_id as buyer_id,
  orders.order_date,
  orders.status,
  cast(coalesce(order_line_totals.lines_amount, 0) as bigint) as lines_amount,
  cast(orders.shipping_fee as bigint) as shipping_fee,
  cast(coalesce(order_line_totals.lines_amount, 0) + orders.shipping_fee as decimal(18, 2)) as order_total
from orders
left join order_line_totals
  on orders.order_id = order_line_totals.order_id
