select
    payment_id,
    order_id,
    amount,
    paid_at,
    _loaded_at
from {{ source('raw', 'payments') }}
