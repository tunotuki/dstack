-- Revenue by order date, as the sales dashboard reports it.
select
  ordered_on as revenue_date,
  sum(amount) as revenue
from orders
where status <> 'cancelled'
group by ordered_on
