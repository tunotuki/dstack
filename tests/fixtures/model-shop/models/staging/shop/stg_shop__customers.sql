with source as (
    select * from {{ source('shop', 'customers') }}
)

select
    customer_id,
    lower(segment) as segment,
    upper(country) as country,
    is_test,
    updated_at
from source
