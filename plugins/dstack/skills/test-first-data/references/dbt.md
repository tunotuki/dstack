# dbt checks

Checked against dbt Core 1.12.7 with dbt-duckdb 1.11.1 on dstack's test project, and the unit test, contract, and constraint statements also with dbt-bigquery 1.12.4 on BigQuery (2026-12-05, sandbox project). Statements marked unverified were read in the dbt documentation and not run.

## Unit test

Unit tests need dbt 1.8 or later. They test SQL models in the current project, and live in a YAML file under `model-paths` (`models/` by default), not under `tests/`.

```yaml
unit_tests:
  # Requirement: the shipping fee is charged once per order, whatever the
  # number of lines.
  - name: fct_orders_charges_shipping_once
    model: fct_orders
    given:
      - input: ref('stg_orders')
        rows:
          - {order_id: t1, customer_id: c1, order_date: 2026-01-01, status: completed, shipping_fee: 500}
      - input: ref('stg_order_lines')
        rows:
          - {line_id: x1, order_id: t1, product: a, quantity: 1, unit_price: 1000}
          - {line_id: x2, order_id: t1, product: b, quantity: 2, unit_price: 1000}
    expect:
      rows:
        - {order_id: t1, lines_amount: 3000, shipping_fee: 500, order_total: 3500}
```

- Give every `ref` and `source` the model reads as an input. Rows may name only the columns the logic reads. The expected rows may name only the columns you assert.
- The model's direct parents must exist in the target, because dbt reads their columns. `dbt build --select <model>` builds them first when they are selected. Otherwise build them empty: `dbt run --select <parents> --empty`.
- `dbt build` runs the unit tests before the model. A failing unit test skips the model and everything downstream, so the bad table is never built.
- Run only unit tests with `dbt test --select "<model>,test_type:unit"`. A unit test exits 1 on failure.
- For an incremental model, override the `is_incremental` macro to test each mode. The expected rows are what the run inserts or merges, not the table afterwards (unverified).
- A model that reads an ephemeral model needs `format: sql` for that input (unverified).

## Data test

A data test runs on the built table and fails when its query returns rows. Use the generic tests in YAML for keys (`unique`, `not_null`, `relationships`, `accepted_values`) and a SQL file under `tests/` that selects the bad rows for anything else. A data test proves the shape of the data, not the arithmetic. Pair it with a unit test when the defect is a computed value.

## Model contract

```yaml
models:
  - name: fct_orders
    config:
      contract:
        enforced: true
    columns:
      - name: order_id
        data_type: varchar
        constraints:
          - type: not_null
```

- Every column needs `name` and `data_type`. dbt checks the query's column names and types before it builds, and fails the build on a mismatch.
- `data_type` is the platform's type name. The example's `varchar` is DuckDB's; on BigQuery write `string` and `int64`, or the build fails with `Type not found: varchar`.
- On BigQuery, write a contract type without parameters (`numeric`, not `numeric(18, 2)`) on a model with a unit test. dbt casts the unit test's rows to the contract types, and BigQuery rejects the cast: `Parameterized types are not allowed in CAST expressions`.
- Which constraints the platform enforces varies. On BigQuery only `not_null` is enforced, and `primary_key`, `unique`, and `foreign_key` are metadata (dbt's model contracts page). Keep the key's uniqueness as a data test there. On BigQuery a table model with a `primary_key` constraint built with a repeated key (`INFORMATION_SCHEMA.TABLE_CONSTRAINTS` shows it with `enforced = NO`), and a null in a `not_null` column failed the build with `Required field id cannot be null`. On a view model dbt ignores the constraints with a warning.
- A contract's breaking change is reported only when dbt compares against a previous manifest. See the **schema-diff** skill.

## Commands

```bash
dbt build --select fct_orders            # unit tests, then the model, then its data tests
dbt build --select fct_orders+           # and everything downstream
dbt test --select "fct_orders,test_type:unit"
dbt build --exclude-resource-type unit_test   # production build without unit tests
```
