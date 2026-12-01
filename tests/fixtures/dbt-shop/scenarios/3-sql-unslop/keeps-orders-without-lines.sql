select customer_id, sum(shipping_fee) as shipping
from dev.stg_orders
where status = 'completed'
group by customer_id
