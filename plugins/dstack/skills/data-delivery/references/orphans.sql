-- Orphan relations: tables and views in production schemas that no dbt node builds any more.
-- dbt never drops the relation of a model you delete, rename, or retire, nor the alias an old model version
-- kept, so the old table stays, stops updating, and keeps answering readers with stale rows.
-- Fill each placeholder:
--   tables_view  the warehouse's table list: information_schema.tables on DuckDB,
--                `<project>`.`region-<region>`.INFORMATION_SCHEMA.TABLES on BigQuery
--   schemas      the production schemas or datasets dbt writes, lowercase and quoted: 'analytics', 'marts'
--                (leave out source and raw schemas, which dbt does not build)
--   owned        one select per relation dbt builds in production, joined by union all, from
--                dbt ls --target prod --resource-type model seed snapshot --exclude config.materialized:ephemeral
--                  --output json --output-keys schema alias  (data-delivery, section 8, has the full command)
--                  select 'analytics' as table_schema, 'fct_orders_v2' as table_name
--                with nothing built, use  select '' as table_schema, '' as table_name  (matches no table)
-- Returns one row per relation no node owns: a candidate for the retirement checklist, not something to drop
-- unread. No rows means every relation in those schemas belongs to a node.
with owned as (
  {{owned}}
)

select
  t.table_schema,
  t.table_name,
  t.table_type
from {{tables_view}} as t
where lower(t.table_schema) in ({{schemas}})
  and not exists (
    select 1
    from owned as o
    where lower(o.table_schema) = lower(t.table_schema)
      and lower(o.table_name) = lower(t.table_name)
  )
order by t.table_schema, t.table_name
