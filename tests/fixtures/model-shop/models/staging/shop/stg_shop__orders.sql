with source as (
    select * from {{ source('shop', 'orders') }}
)

select
    order_id,
    customer_id,
    ordered_at,
    cast(amount as decimal(12, 2)) as amount
from source
