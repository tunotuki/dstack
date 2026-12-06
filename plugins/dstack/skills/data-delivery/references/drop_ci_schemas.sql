{#- Drops the schemas (BigQuery datasets) a CI run built. Copy into your project's macros/.

    dbt run-operation drop_ci_schemas --target ci

    It drops the ci target's schema and every schema the project's nodes resolve to that starts with it plus an
    underscore (custom schemas, and the audit schema store_failures writes), in the ci target's database only.
    It refuses any target but `ci`, and a target schema that does not start with the var ci_schema_prefix
    (default `ci_`), so a mistyped target cannot drop production. On BigQuery, dbt-bigquery deletes each dataset
    with its contents. -#}
{% macro drop_ci_schemas() %}
  {%- set prefix = var('ci_schema_prefix', 'ci_') -%}
  {%- if target.name != 'ci' or not target.schema.startswith(prefix) -%}
    {{ exceptions.raise_compiler_error(
        "drop_ci_schemas runs only on the ci target with a schema starting with '" ~ prefix ~ "', not target '"
        ~ target.name ~ "' with schema '" ~ target.schema ~ "'") }}
  {%- endif -%}
  {%- set schemas = [target.schema] -%}
  {%- for node in graph.nodes.values() -%}
    {%- if node.database == target.database and node.schema.startswith(target.schema ~ '_')
          and node.schema not in schemas -%}
      {%- do schemas.append(node.schema) -%}
    {%- endif -%}
  {%- endfor -%}
  {%- for schema in schemas -%}
    {%- do log("drop_ci_schemas: dropping " ~ target.database ~ "." ~ schema, info=true) -%}
    {%- do adapter.drop_schema(api.Relation.create(database=target.database, schema=schema)) -%}
  {%- endfor -%}
{% endmacro %}
