-- Freshness of a layer against the layer it reads, by the content of the
-- newest period. Fill `source` and `target` with SELECTs that return
-- period (a date or timestamp truncated to the load's period) and amount (a
-- quantity both sides must agree on for that period). Apply the same filters
-- on both sides. Fill `tolerance` with the largest absolute gap you
-- accept, 0 for integer amounts.
-- Returns one row. ok is 1 when the target's newest period is the source's
-- newest period and holds the same amount. A target that has the newest
-- period with half its rows fails, because it is not yet fresh.
-- This compares two layers, not a layer and the clock. The age of the newest
-- period against the current date needs the engine's date functions; add it
-- as a separate check where a deadline applies.
with source_rows as (
  select orders.order_date as period, order_lines.quantity * order_lines.unit_price as amount
  from {{ ref('stg_orders') }} as orders
  inner join {{ ref('stg_order_lines') }} as order_lines
    on order_lines.order_id = orders.order_id
  where orders.status = 'completed'

  union all

  select order_date as period, shipping_fee as amount
  from {{ ref('stg_orders') }}
  where status = 'completed'
),

target_rows as (
  select order_date as period, revenue as amount
  from {{ ref('fct_daily_revenue') }}
),

newest as (
  select max(period) as period
  from source_rows
),

measured as (
  select
    (select period from newest) as source_newest,
    (select max(period) from target_rows) as target_newest,
    (select coalesce(sum(amount), 0) from source_rows where period = (select period from newest))
      as source_amount_in_newest,
    (select count(*) from target_rows where period = (select period from newest)) as target_rows_in_newest,
    (select coalesce(sum(amount), 0) from target_rows where period = (select period from newest))
      as target_amount_in_newest
)

select
  source_newest,
  target_newest,
  source_amount_in_newest,
  target_rows_in_newest,
  target_amount_in_newest,
  case
    when source_newest is not null and target_newest = source_newest and target_rows_in_newest > 0
      and abs(target_amount_in_newest - source_amount_in_newest) <= 0 then 1
    else 0
  end as ok
from measured
