-- Compares the keys a target holds with the keys its source holds, one row
-- per period, so a late, missed, or doubled row shows the period it belongs
-- to. Fill `source` and `target` with SELECTs that return row_key (the column
-- or expression that names one row, never null) and period (the date or
-- partition the row belongs to). Apply the same filters on both sides, and
-- read the source after its de-duplication, so a re-sent row counts once.
-- Returns one row per period that either side has. source_keys counts the
-- distinct keys in the source, target_rows the rows in the target,
-- missing_rows the source keys the target lacks, extra_rows the target rows
-- whose key the source lacks, and repeated_rows the target rows beyond the
-- first per key. ok is 1 when all three are 0.
-- A key whose period changed between the two sides shows as missing in one
-- period and extra in the other.
-- No rows at all means neither side has a row in the window. Treat that as a
-- failure: a check over no rows proves nothing.
with source_rows as (
  {{source}}
),

target_rows as (
  {{target}}
),

source_keys as (
  select distinct row_key, period
  from source_rows
),

target_keys as (
  select row_key, period, count(*) as copies
  from target_rows
  group by row_key, period
),

matched as (
  select
    coalesce(source_keys.period, target_keys.period) as period,
    case when source_keys.row_key is null then 0 else 1 end as in_source,
    coalesce(target_keys.copies, 0) as copies
  from source_keys
  full outer join target_keys
    on target_keys.row_key = source_keys.row_key
    and target_keys.period = source_keys.period
),

per_period as (
  select
    period,
    sum(in_source) as source_keys,
    sum(copies) as target_rows,
    sum(case when in_source = 1 and copies = 0 then 1 else 0 end) as missing_rows,
    sum(case when in_source = 0 then copies else 0 end) as extra_rows,
    sum(case when in_source = 1 and copies > 1 then copies - 1 else 0 end) as repeated_rows
  from matched
  group by period
)

select
  period,
  source_keys,
  target_rows,
  missing_rows,
  extra_rows,
  repeated_rows,
  case when missing_rows = 0 and extra_rows = 0 and repeated_rows = 0 then 1 else 0 end as ok
from per_period
order by period
