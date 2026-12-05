-- Readable by everyone: aggregated, with no column that names a person.
select
    c.country,
    o.order_date,
    count(*) as orders,
    sum(o.amount) as revenue
from {{ ref('fct_orders') }} as o
inner join {{ ref('stg_customers') }} as c
    on o.customer_id = c.customer_id
group by c.country, o.order_date
