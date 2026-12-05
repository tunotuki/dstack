-- Snapshot of every column in one BigQuery dataset, in the shape
-- schema-diff.sql reads. Fill in the project and dataset placeholders. Narrow it with
-- `where table_name in (...)` for a large dataset.
-- Not run by dstack's tests: the column names follow the INFORMATION_SCHEMA.COLUMNS
-- reference (https://docs.cloud.google.com/bigquery/docs/information-schema-columns),
-- and the query is unverified against BigQuery.
select
  table_name,
  column_name,
  ordinal_position,
  data_type,
  is_nullable,
  is_partitioning_column,
  clustering_ordinal_position
from `{{project}}.{{dataset}}`.INFORMATION_SCHEMA.COLUMNS
