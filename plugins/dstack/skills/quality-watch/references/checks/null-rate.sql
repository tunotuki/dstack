-- Null-rate check for one column. Fill `table` with the table (or a dbt
-- ref), `column` with the column, and `max_null_rate` with the highest
-- share of null values the column's readers accept, between 0 and 1.
-- Returns one row. ok is 1 when the table has rows and the share of nulls is
-- at most the limit. An empty table fails.
with measured as (
  select
    count(*) as row_count,
    count(*) - count({{column}}) as null_count
  from {{table}}
)

select
  row_count,
  null_count,
  case when row_count = 0 then null else 1.0 * null_count / row_count end as null_rate,
  case when row_count > 0 and null_count <= {{max_null_rate}} * row_count then 1 else 0 end as ok
from measured
