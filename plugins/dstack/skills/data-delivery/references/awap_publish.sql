{#- The publish step of data-delivery's audit-write-audit-publish deploy. Copy into your project's macros/.

    dbt run-operation awap_publish --target prod --args '{"pairs": [...]}'     (awap_gate.py publish builds the pairs)
    dbt run-operation drop_awap_schemas --target awap                         (the workflow's cleanup step)

    awap_publish replaces each production table with the staged one it was audited as. A pair is
    {"model": ..., "from": {"database", "schema", "alias"}, "to": {...}}.
    - DuckDB: `create or replace table ... as select`, all pairs in one transaction. If one fails, none is
      published.
    - BigQuery (not run for a table as the clone source): `create or replace table <prod> clone <staged>`, one
      statement per pair. A multi-statement transaction cannot contain DDL on permanent tables (the multi-statement
      transactions page, Limitations), so a failure partway leaves the pairs before it published and the ones
      after it old. The destination dataset of a clone must be in the same region as the staged table (the table
      clones page). Per its billing rules, data deleted from the base table that a clone still holds is charged to
      the clone, so the clone keeps it and dropping the staging dataset afterwards is expected to be safe; not run.
    - Any other adapter: it refuses to run, because nobody has checked what publishing means there.

    drop_awap_schemas drops the awap target's schema and the schemas its nodes resolve to that start with it plus
    an underscore, in the awap target's database. It refuses any target but `awap`, and a schema that does not
    start with `awap_`. -#}
{% macro awap_publish(pairs) %}
  {%- if target.name != 'prod' -%}
    {{ exceptions.raise_compiler_error("awap_publish runs only on the prod target, not '" ~ target.name ~ "'") }}
  {%- endif -%}
  {%- if adapter.type() not in ['duckdb', 'bigquery'] -%}
    {{ exceptions.raise_compiler_error("awap_publish is written for duckdb and bigquery, not " ~ adapter.type()) }}
  {%- endif -%}
  {%- if not pairs -%}
    {{ exceptions.raise_compiler_error("awap_publish got no pairs; nothing to publish is not a publish") }}
  {%- endif -%}
  {%- set transactional = adapter.type() == 'duckdb' -%}
  {%- for pair in pairs -%}
    {%- do adapter.create_schema(api.Relation.create(database=pair.to.database, schema=pair.to.schema)) -%}
  {%- endfor -%}
  {%- set statements = [] -%}
  {%- for pair in pairs -%}
    {%- set staged = api.Relation.create(database=pair['from'].database, schema=pair['from'].schema, identifier=pair['from'].alias, type='table') -%}
    {%- set live = api.Relation.create(database=pair.to.database, schema=pair.to.schema, identifier=pair.to.alias, type='table') -%}
    {%- if transactional -%}
      {%- do statements.append('create or replace table ' ~ live ~ ' as select * from ' ~ staged) -%}
    {%- else -%}
      {%- do statements.append('create or replace table ' ~ live ~ ' clone ' ~ staged) -%}
    {%- endif -%}
  {%- endfor -%}
  {%- if transactional -%}
    {#- One request, so one transaction: dbt may run separate statements on separate cursors. -#}
    {%- do run_query('begin transaction; ' ~ statements | join('; ') ~ '; commit;') -%}
  {%- else -%}
    {%- for statement in statements -%}{%- do run_query(statement) -%}{%- endfor -%}
  {%- endif -%}
  {%- for statement in statements -%}{%- do log('awap_publish: ' ~ statement, info=true) -%}{%- endfor -%}
{% endmacro %}

{% macro drop_awap_schemas() %}
  {%- if target.name != 'awap' or not target.schema.startswith('awap_') -%}
    {{ exceptions.raise_compiler_error(
        "drop_awap_schemas runs only on the awap target with a schema starting with 'awap_', not target '"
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
    {%- do log("drop_awap_schemas: dropping " ~ target.database ~ "." ~ schema, info=true) -%}
    {%- do adapter.drop_schema(api.Relation.create(database=target.database, schema=schema)) -%}
  {%- endfor -%}
{% endmacro %}
