-- Snapshot of every column in one DuckDB schema, in the shape schema-diff.sql
-- reads. Replace the schema placeholder in the WHERE clause. DuckDB has no partitioning
-- or clustering metadata here, so both columns are constant.
-- information_schema.columns covers every attached database, and two of them
-- can each hold a schema of the same name, so the snapshot keeps to the
-- current database. For a schema in another attached database, replace
-- current_database() with that database's name, quoted.
select
  table_name,
  column_name,
  ordinal_position,
  upper(data_type) as data_type,
  is_nullable,
  'NO' as is_partitioning_column,
  cast(null as integer) as clustering_ordinal_position
from information_schema.columns
where table_catalog = current_database()
  and table_schema = '{{schema}}'
