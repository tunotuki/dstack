-- Erasure proof: how many rows for the erased keys remain in each table.
-- Fill `remaining` with one select per table that held the person, joined by
-- union all, each returning the table's name and the count of its rows for
-- the erased keys:
--   select 'raw.customers' as table_name, count(*) as remaining_rows
--   from raw.customers where customer_id in ('c2')
-- List every table the inventory found: sources, every persisted model
-- (incremental models and snapshots keep rows a rebuild would drop), and the
-- copies outside dbt. A view needs no line; its base tables do.
-- Returns one row per table. ok is 1 when no row remains in that table.
with remaining as (
  {{remaining}}
)

select
  table_name,
  remaining_rows,
  case when remaining_rows = 0 then 1 else 0 end as ok
from remaining
order by table_name
