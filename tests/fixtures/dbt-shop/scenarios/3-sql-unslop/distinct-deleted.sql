select o.customer_id, sum(o.shipping_fee) as shipping
from dev.stg_orders as o
inner join dev.stg_order_lines as l
  on l.order_id = o.order_id
where o.status = 'completed'
group by o.customer_id
