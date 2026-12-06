select
    customer_id,
    full_name,
    email,
    phone,
    birth_date,
    country
from {{ source('raw', 'customers') }}
