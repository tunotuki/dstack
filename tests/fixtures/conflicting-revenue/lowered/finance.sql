select
  order_id as metric_key,
  invoiced_on as period,
  amount - refunded_amount as amount
from orders
where invoiced_on is not null
  and is_test = 0
