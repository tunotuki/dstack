select
    customer_id,
    lower(trim(email)) as email,
    full_name,
    country,
    birth_date,
    _loaded_at
from {{ source('raw', 'customers') }}
