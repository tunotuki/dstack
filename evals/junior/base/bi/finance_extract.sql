-- Scheduled by the BI tool every morning (not part of dbt).
select order_id, order_date, amt
from dev.fct_orders
where status = 'paid'
