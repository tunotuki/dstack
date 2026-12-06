select
    order_id,
    customer_id,
    amt,
    status,
    cast(ordered_at as date) as order_date,
    ordered_at
from {{ ref('stg_orders') }}
