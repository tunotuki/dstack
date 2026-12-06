-- Revenue by the segment the customer had when ordering, reportable customers only.
select
    orders.segment_at_order as segment,
    sum(orders.amount) as revenue,
    count(*) as orders
from {{ ref('fct_orders') }} as orders
inner join {{ ref('dim_customers') }} as customers
    on customers.customer_id = orders.customer_id
where customers.is_reportable
group by 1
