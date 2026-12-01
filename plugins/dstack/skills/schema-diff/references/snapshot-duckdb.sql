-- Snapshot of every column in one DuckDB schema, in the shape schema-diff.sql
-- reads. Replace the schema placeholder in the WHERE clause. DuckDB has no partitioning
-- or clustering metadata here, so both columns are constant.
select
  table_name,
  column_name,
  ordinal_position,
  upper(data_type) as data_type,
  is_nullable,
  'NO' as is_partitioning_column,
  cast(null as integer) as clustering_ordinal_position
from information_schema.columns
where table_schema = '{{schema}}'
