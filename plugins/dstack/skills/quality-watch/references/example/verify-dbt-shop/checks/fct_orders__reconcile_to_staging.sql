-- Reconciliation of one conserved quantity across a layer boundary.
-- Fill `source` and `target` with SELECTs that return one column,
-- amount: the quantity that must arrive unchanged, at whatever grain each
-- side has (order lines on one side and orders on the other is fine). Apply
-- the same filters on both sides. Fill `tolerance` with the largest
-- absolute gap you accept, 0 for integer amounts.
-- Returns one row. ok is 1 when both sides have rows, no amount is null, and
-- the totals differ by at most the tolerance. A null amount fails the check,
-- because sum() skips it and would hide a value that did not arrive.
with source_rows as (
  select quantity * unit_price as amount
  from {{ ref('stg_order_lines') }}

  union all

  select shipping_fee as amount
  from {{ ref('stg_orders') }}
),

target_rows as (
  select order_total as amount
  from {{ ref('fct_orders') }}
),

measured as (
  select
    (select count(*) from source_rows) as source_rows,
    (select count(*) from target_rows) as target_rows,
    (select coalesce(sum(amount), 0) from source_rows) as source_total,
    (select coalesce(sum(amount), 0) from target_rows) as target_total,
    (select count(*) from source_rows where amount is null)
      + (select count(*) from target_rows where amount is null) as null_amounts
)

select
  source_rows,
  target_rows,
  source_total,
  target_total,
  target_total - source_total as gap,
  null_amounts,
  case
    when source_rows > 0 and target_rows > 0 and null_amounts = 0
      and abs(target_total - source_total) <= 0 then 1
    else 0
  end as ok
from measured
