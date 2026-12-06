-- Group sizes of a release: how many rows share each combination of the
-- columns a reader sees together.
-- Fill three placeholders:
--   {{table}}    the table or view that will be released
--   {{columns}}  the released columns that could identify a person in
--                combination (age band, region, month, product, ...), as a
--                comma-separated list. Leave out columns that are aggregated
--                measures (amounts, counts).
--   {{min_size}} the smallest group size the user and the recipient accept.
--                This query measures; it does not say what is enough.
-- Run it on one row per person. On a table with many rows per person, such as
-- events, one person inflates a group and this measures rows, not people.
-- For an aggregate release, drop the measure columns first (or select only
-- the {{columns}} you release): with them, every row is its own group.
-- Returns one row: the number of groups, the smallest group, and how many
-- rows (and groups) sit in a group smaller than {{min_size}}. A NULL counts as
-- a value, so rows with a missing column form their own group.
with grouped as (
  select count(*) as group_size
  from {{table}}
  group by {{columns}}
)

select
  count(*) as group_count,
  min(group_size) as smallest_group,
  sum(case when group_size < {{min_size}} then 1 else 0 end) as small_groups,
  sum(case when group_size < {{min_size}} then group_size else 0 end) as rows_in_small_groups
from grouped
