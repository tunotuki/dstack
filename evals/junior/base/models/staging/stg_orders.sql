select
    order_id,
    customer_id,
    amount as amt,
    status,
    ordered_at,
    updated_at,
    _loaded_at
from {{ source('raw', 'orders') }}
