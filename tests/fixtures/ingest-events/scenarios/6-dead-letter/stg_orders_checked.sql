{{ config(materialized='view') }}

-- Every landed row, once, with the first rule it breaks. Both the clean model
-- and the dead-letter model read this view, so the rules are written once.
with parsed as (
  select
    order_id,
    status,
    amount,
    updated_at,
    _loaded_at,
    try_cast(amount as integer) as amount_value,
    try_cast(updated_at as timestamp) as updated_at_value
  from {{ source('raw', 'orders_landed') }}
)

select
  md5(concat_ws('|', coalesce(order_id, '<null>'), coalesce(status, '<null>'), coalesce(amount, '<null>'), coalesce(updated_at, '<null>'))) as record_id,
  order_id,
  status,
  amount,
  updated_at,
  _loaded_at,
  amount_value,
  updated_at_value,
  case
    when order_id is null or order_id = '' then 'order_id is missing'
    when updated_at_value is null then 'updated_at is not a timestamp'
    when amount_value is null then 'amount is not an integer'
    when amount_value < 0 then 'amount is negative'
    when status is null or status not in ('placed', 'shipped', 'cancelled', 'refunded') then 'status is not allowed'
  end as reject_reason
from parsed
