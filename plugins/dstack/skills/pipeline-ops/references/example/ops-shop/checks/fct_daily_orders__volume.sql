-- Row count of one period against the periods before it. Fill `counts` with a
-- SELECT that returns period and row_count, one row per period. Fill `period`
-- with an expression for the period to judge: the newest complete one, such
-- as yesterday for a daily load, never the period still loading. Fill
-- `baseline_periods` with how many earlier periods to average, and
-- `min_ratio` and `max_ratio` with the share of that average the judged
-- period may hold.
-- Returns one row. ok is 1 when the judged period's row count is between
-- min_ratio and max_ratio times the average of the baseline_periods periods
-- before it, and the baseline holds that many periods with rows. A judged
-- period with no rows counts 0 and fails. A period with no rows is missing
-- from `counts`, and the baseline takes the newest baseline_periods periods
-- that do have rows, so a gap is filled by an older period and passes
-- unseen; the check fails on a short baseline only when fewer periods exist.
-- Build `counts` from a calendar of periods (a missing one counts 0) if a
-- gap in the baseline must count as an empty period.
-- This catches a partial load and a doubled load that pass the grain check.
with counts as (
  select order_date as period, orders as row_count
  from {{ ref('fct_daily_orders') }}
),

judged as (
  select coalesce(sum(row_count), 0) as row_count
  from counts
  where period = cast(cast(now() at time zone 'UTC' as timestamp) as date) - 1
),

recent as (
  select row_count
  from counts
  where period < cast(cast(now() at time zone 'UTC' as timestamp) as date) - 1
  order by period desc
  limit 7
),

baseline as (
  select
    count(*) as periods,
    avg(1.0 * row_count) as avg_rows
  from recent
)

select
  cast(cast(now() at time zone 'UTC' as timestamp) as date) - 1 as period,
  judged.row_count,
  baseline.avg_rows,
  baseline.periods,
  case
    when baseline.periods = 7 and baseline.avg_rows > 0
      and judged.row_count >= 0.5 * baseline.avg_rows
      and judged.row_count <= 1.5 * baseline.avg_rows then 1
    else 0
  end as ok
from judged
cross join baseline
