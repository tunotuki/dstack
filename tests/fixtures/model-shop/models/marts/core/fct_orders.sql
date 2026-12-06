select
    order_id,
    customer_id,
    ordered_at,
    amount,
    segment_at_order
from {{ ref('int_orders__segment_at_order') }}
