select
    order_date,
    count(*) as paid_orders,
    sum(amt) as revenue
from {{ ref('fct_orders') }}
where status = 'paid'
group by order_date
