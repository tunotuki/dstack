-- The one customer dimension: the latest version of every customer the
-- snapshot has seen, deleted ones included, so no fact loses its customer.
-- Every mart that needs a customer attribute or the definition of a
-- reportable customer reads it from here.
with versions as (
    select
        *,
        row_number() over (partition by customer_id order by valid_from desc) as recency
    from {{ ref('stg_shop__customers_history') }}
)

select
    customer_id,
    segment,
    country,
    is_test,
    not is_current as is_deleted,
    is_current and not is_test as is_reportable
from versions
where recency = 1
