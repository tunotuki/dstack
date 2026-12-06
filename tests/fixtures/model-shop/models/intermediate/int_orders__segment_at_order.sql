-- The customer's segment when the order was placed: the version of the
-- customer whose validity range contains ordered_at.
with orders as (
    select * from {{ ref('stg_shop__orders') }}
),

history as (
    select * from {{ ref('stg_shop__customers_history') }}
)

select
    orders.order_id,
    orders.customer_id,
    orders.ordered_at,
    orders.amount,
    history.segment as segment_at_order
from orders
left join history
    on history.customer_id = orders.customer_id
    and orders.ordered_at >= history.valid_from
    and (history.valid_to is null or orders.ordered_at < history.valid_to)
