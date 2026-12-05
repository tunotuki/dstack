-- Values outside the range readers accept. Fill `values` with a SELECT of
-- one column named value, with the rows to judge. Fill `low` and `high` with
-- the smallest and largest accepted values, and `max_bad_rows` with how many
-- rows outside the range readers accept, usually 0.
-- Returns one row. ok is 1 when there are rows and at most max_bad_rows of
-- them are outside the range. A null is not out of range here; the null-rate
-- template judges nulls, so pair the two when nulls matter.
with judged as (
  select amount as value
  from {{ ref('stg_orders') }}
),

measured as (
  select
    count(*) as row_count,
    coalesce(sum(case when value is null then 1 else 0 end), 0) as null_values,
    coalesce(sum(case when value < 0 or value > 10000 then 1 else 0 end), 0) as out_of_range
  from judged
)

select
  row_count,
  null_values,
  out_of_range,
  case when row_count > 0 and out_of_range <= 0 then 1 else 0 end as ok
from measured
