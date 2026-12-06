-- The facts for choosing a date partition column on BigQuery, in one row:
--   row_count          rows in the table
--   null_rows          rows with no date; they land in the __NULL__ partition
--   days, months       distinct days and months: the partition count at each granularity
--   first_day, last_day
--   busiest_day_rows   rows on the busiest day
--   out_of_range_rows  rows before 1960-01-01 or after 2159-12-31; they land in __UNPARTITIONED__
-- Placeholders: table is the table or a dry-run-checked sample of it, and column the
-- candidate column (a DATE, TIMESTAMP, or DATETIME). Run it once per candidate.
with per_day as (
  select cast({{column}} as date) as day, count(*) as row_count
  from {{table}}
  group by 1
)
select
  sum(row_count) as row_count,
  sum(case when day is null then row_count else 0 end) as null_rows,
  count(day) as days,
  count(distinct substr(cast(day as string), 1, 7)) as months,
  min(day) as first_day,
  max(day) as last_day,
  max(case when day is not null then row_count end) as busiest_day_rows,
  sum(case when day < date '1960-01-01' or day > date '2159-12-31' then row_count else 0 end) as out_of_range_rows
from per_day
