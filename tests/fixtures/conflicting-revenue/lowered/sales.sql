select
  order_id as metric_key,
  ordered_on as period,
  amount as amount
from orders
where status <> 'cancelled'
