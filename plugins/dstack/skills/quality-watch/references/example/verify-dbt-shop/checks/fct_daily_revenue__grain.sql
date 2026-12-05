-- Grain check for one table: one row per key, and every row has a key.
-- Fill `table` with the table (or a dbt ref), and `key` with the
-- expression that names one row. For a composite key, concatenate the parts
-- with a separator that cannot occur in them, in an expression that is null when
-- any part is null (`a || '|' || b`, or concat() on BigQuery). Do not use the
-- engine's struct: a struct with one null part is not null, so a partly null key
-- would pass the null check.
-- Returns one row. ok is 1 when the table has rows, no key is null, and no
-- key repeats. An empty table fails, because a check over no rows proves
-- nothing.
with keyed as (
  select order_date as grain_key
  from {{ ref('fct_daily_revenue') }}
),

repeated as (
  select grain_key
  from keyed
  where grain_key is not null
  group by grain_key
  having count(*) > 1
),

measured as (
  select
    (select count(*) from keyed) as row_count,
    (select count(*) from keyed where grain_key is null) as null_keys,
    (select count(*) from repeated) as repeated_keys
)

select
  row_count,
  null_keys,
  repeated_keys,
  case when row_count > 0 and null_keys = 0 and repeated_keys = 0 then 1 else 0 end as ok
from measured
