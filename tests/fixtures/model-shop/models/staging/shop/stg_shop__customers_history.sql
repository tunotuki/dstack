with snapshot as (
    select * from {{ ref('snap_shop__customers') }}
)

select
    customer_id,
    lower(segment) as segment,
    upper(country) as country,
    is_test,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    dbt_valid_to is null as is_current
from snapshot
