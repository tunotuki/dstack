{{ config(materialized='view') }}

select order_id, status, amount
from {{ ref('orders') }}
where not is_deleted
