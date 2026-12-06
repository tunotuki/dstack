select
    customer_id,
    segment,
    country,
    is_test,
    valid_from,
    valid_to,
    is_current
from {{ ref('stg_shop__customers_history') }}
