-- Net revenue by invoice date. Implements Net Revenue in METRICS.md.
select
  invoiced_on as revenue_date,
  sum(amount - refunded_amount) as revenue
from orders
where invoiced_on is not null
  and is_test = 0
group by invoiced_on
