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
-- Row access policies (BigQuery): run this as a principal that sees every row
-- of every listed table. A principal outside a table's policies reads 0 rows
-- with no error, so ok would be 1 while the rows remain. Check first that a
-- policy with filter_predicate TRUE names the running principal or one of its
-- groups (bq ls --row_access_policies <dataset>.<table>), or that the table
-- has no policy (<dataset>.INFORMATION_SCHEMA.ROW_ACCESS_POLICIES).
with remaining as (
  {{remaining}}
)

select
  table_name,
  remaining_rows,
  case when remaining_rows = 0 then 1 else 0 end as ok
from remaining
order by table_name
