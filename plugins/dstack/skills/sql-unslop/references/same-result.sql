-- Proves that two queries return the same rows, duplicates included, so a
-- rewrite did not change the result. Fill `before` and `after` with the two
-- queries, each returning the same columns in the same order, and fill
-- `columns` (it appears twice) with that column list. Round floating-point
-- columns to the precision readers use in both queries first.
-- Returns one row. ok is 1 when both queries return rows and every distinct
-- row appears the same number of times in each. GROUP BY puts nulls in one
-- group, so a row with a null compares equal to the same row with a null.
with tagged as (
  select *, 1 as in_before, 0 as in_after from (
    {{before}}
  ) as before_query

  union all

  select *, 0 as in_before, 1 as in_after from (
    {{after}}
  ) as after_query
),

per_row as (
  select
    {{columns}},
    sum(in_before) as before_copies,
    sum(in_after) as after_copies
  from tagged
  group by {{columns}}
),

measured as (
  select
    coalesce(sum(before_copies), 0) as before_rows,
    coalesce(sum(after_copies), 0) as after_rows,
    coalesce(sum(case when before_copies > after_copies then before_copies - after_copies else 0 end), 0)
      as rows_only_in_before,
    coalesce(sum(case when after_copies > before_copies then after_copies - before_copies else 0 end), 0)
      as rows_only_in_after
  from per_row
)

select
  before_rows,
  after_rows,
  rows_only_in_before,
  rows_only_in_after,
  case
    when before_rows > 0 and rows_only_in_before = 0 and rows_only_in_after = 0 then 1
    else 0
  end as ok
from measured
