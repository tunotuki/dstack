-- Lists every key that is null or appears more than once in either lowered
-- definition. Must return no rows before compare-definitions.sql is run.
-- Replace the two placeholders below with SELECTs that return metric_key,
-- period, and amount.
with definition_a as (
  {{definition_a}}
),

definition_b as (
  {{definition_b}}
)

select
  'a' as side,
  metric_key,
  count(*) as row_count
from definition_a
group by metric_key
having count(*) > 1 or metric_key is null

union all

select
  'b' as side,
  metric_key,
  count(*) as row_count
from definition_b
group by metric_key
having count(*) > 1 or metric_key is null

order by side, metric_key
