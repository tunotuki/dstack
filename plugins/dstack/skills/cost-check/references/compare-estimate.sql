-- Compares dry-run estimates with the bytes the real runs processed.
-- Replace the placeholders:
--   estimates  a SELECT of label, estimated_bytes: one row per query you dry-ran.
--   actuals    a SELECT of label, bytes_processed, bytes_billed, cache_hit:
--              one row per label, summed over the label's jobs.
--   tolerance  the fraction of the estimate a run may differ by, such as 0.1.
-- Returns one row per label with its class. Every class other than
-- as_estimated needs an explanation before the number is trusted.
with estimates as (
  {{estimates}}
),

actuals as (
  {{actuals}}
),

settings as (
  select {{tolerance}} as tolerance
)

select
  coalesce(e.label, a.label) as label,
  e.estimated_bytes,
  a.bytes_processed,
  a.bytes_billed,
  case
    when a.label is null then 'not_run'
    when e.label is null then 'not_estimated'
    when a.cache_hit then 'cache_hit'
    when a.bytes_processed > e.estimated_bytes * (1 + settings.tolerance) then 'above_estimate'
    when a.bytes_processed < e.estimated_bytes * (1 - settings.tolerance) then 'below_estimate'
    else 'as_estimated'
  end as result,
  a.bytes_billed - a.bytes_processed as billed_over_processed
from estimates as e
full outer join actuals as a
  on e.label = a.label
cross join settings
order by label
