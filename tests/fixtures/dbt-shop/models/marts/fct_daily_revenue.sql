-- One row per order date with at least one completed order.
select
  order_date,
  count(*) as orders,
  sum(order_total) as revenue
from {{ ref('fct_orders') }}
where status = 'completed'
group by order_date
