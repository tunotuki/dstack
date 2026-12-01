-- Compares two snapshots of a schema's columns, before and after a change.
-- Replace the before and after placeholders with snapshot SELECTs from
-- snapshot-duckdb.sql or snapshot-bigquery.sql. Each returns table_name,
-- column_name, ordinal_position, data_type, is_nullable,
-- is_partitioning_column, and clustering_ordinal_position.
-- Returns one row per difference and the impact it has on the table's readers
-- and writers. No rows means the two schemas match.
with before_columns as (
  {{before}}
),

after_columns as (
  {{after}}
),

before_tables as (
  select distinct table_name from before_columns
),

after_tables as (
  select distinct table_name from after_columns
),

paired as (
  select
    coalesce(b.table_name, a.table_name) as table_name,
    coalesce(b.column_name, a.column_name) as column_name,
    b.column_name as before_column,
    a.column_name as after_column,
    b.data_type as data_type_before,
    a.data_type as data_type_after,
    b.is_nullable as nullable_before,
    a.is_nullable as nullable_after,
    b.is_partitioning_column as partitioning_before,
    a.is_partitioning_column as partitioning_after,
    b.clustering_ordinal_position as clustering_before,
    a.clustering_ordinal_position as clustering_after
  from before_columns as b
  full outer join after_columns as a
    on b.table_name = a.table_name
    and b.column_name = a.column_name
),

-- Order among the columns both sides share, so that a removed or added
-- column does not count as moving the others.
shared_order as (
  select
    b.table_name,
    b.column_name,
    rank() over (partition by b.table_name order by b.ordinal_position) as rank_before,
    rank() over (partition by a.table_name order by a.ordinal_position) as rank_after
  from before_columns as b
  inner join after_columns as a
    on b.table_name = a.table_name
    and b.column_name = a.column_name
),

differences as (
  select table_name, column_name, 'column_removed' as change, 'breaks_readers' as impact
  from paired
  where after_column is null
    and table_name in (select table_name from after_tables)

  union all

  select table_name, column_name, 'column_added', 'additive'
  from paired
  where before_column is null
    and table_name in (select table_name from before_tables)

  union all

  select table_name, column_name, 'type_changed', 'breaks_readers'
  from paired
  where before_column is not null
    and after_column is not null
    and data_type_before is distinct from data_type_after

  union all

  select table_name, column_name, 'became_nullable', 'breaks_readers'
  from paired
  where nullable_before = 'NO' and nullable_after = 'YES'

  union all

  select table_name, column_name, 'became_required', 'breaks_writers'
  from paired
  where nullable_before = 'YES' and nullable_after = 'NO'

  union all

  select table_name, column_name, 'partitioning_changed', 'changes_cost'
  from paired
  where before_column is not null
    and after_column is not null
    and partitioning_before is distinct from partitioning_after

  union all

  select table_name, column_name, 'clustering_changed', 'changes_cost'
  from paired
  where before_column is not null
    and after_column is not null
    and clustering_before is distinct from clustering_after

  union all

  select table_name, column_name, 'position_changed', 'breaks_positional'
  from shared_order
  where rank_before <> rank_after

  union all

  select table_name, null, 'table_removed', 'breaks_readers'
  from before_tables
  where table_name not in (select table_name from after_tables)

  union all

  select table_name, null, 'table_added', 'additive'
  from after_tables
  where table_name not in (select table_name from before_tables)
)

select
  d.table_name,
  d.column_name,
  d.change,
  d.impact,
  p.data_type_before,
  p.data_type_after,
  p.nullable_before,
  p.nullable_after
from differences as d
left join paired as p
  on d.table_name = p.table_name
  and d.column_name = p.column_name
order by d.table_name, coalesce(d.column_name, ''), d.change
