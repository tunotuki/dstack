-- Returns a row for each limit that is broken: the share of rows the newest
-- delivery sent to the dead letter, and the number of entries still open.
with newest as (
  select max(_loaded_at) as loaded_at from {{ ref('stg_orders_checked') }}
),

delivery as (
  select
    count(*) as received,
    sum(case when reject_reason is not null then 1 else 0 end) as rejected
  from {{ ref('stg_orders_checked') }}
  where _loaded_at = (select loaded_at from newest)
),

open_entries as (
  select count(*) as n from {{ ref('orders_dead_letter_open') }}
)

select 'newest delivery over the share limit' as breach, rejected as observed, received as of_total
from delivery
where rejected > {{ var('dead_letter_max_share', 0.25) }} * received

union all

select 'open entries over the cap' as breach, n as observed, {{ var('dead_letter_max_open', 50) }} as of_total
from open_entries
where n > {{ var('dead_letter_max_open', 50) }}
