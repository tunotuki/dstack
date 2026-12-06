select
    order_id,
    customer_id,
    amount,
    cast(ordered_at as date) as order_date,
    _loaded_at
from {{ source('raw', 'orders') }}
