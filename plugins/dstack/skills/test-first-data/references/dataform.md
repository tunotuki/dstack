# Dataform checks

Read in the Dataform documentation (https://docs.cloud.google.com/dataform/docs/test-data). None of this was run by dstack's tests, so all of it is unverified.

## Unit test

Dataform core 3.0.56 and later runs unit tests. Each lives in its own `.sqlx` file under `definitions/`, and mocks every dependency of the action it tests with an `input` block. Each input holds at most 100 rows.

```sqlx
config {
  type: "test",
  dataset: "fct_orders"
}

input "stg_orders" {
  select 't1' as order_id, date '2026-01-01' as order_date, 'completed' as status, cast(500 as int64) as shipping_fee
}

input "stg_order_lines" {
  select 't1' as order_id, cast(1 as int64) as quantity, cast(1000 as int64) as unit_price
  union all
  select 't1', cast(2 as int64), cast(1000 as int64)
}

select 't1' as order_id, cast(3000 as int64) as lines_amount, cast(500 as int64) as shipping_fee, cast(3500 as int64) as order_total
```

- The query after the inputs is the expected output. The documentation recommends an `ORDER BY` on both the action and the expected query, and explicit casts in the mock rows.
- Run unit tests from the workspace's Execute panel with the Unit tests execution mode, or through the API. A test resolves to `SUCCESS` or `FAILURE`, and the compiled graph shows the actual and expected scripts to compare.

## Assertion

An assertion runs after the table builds and fails when its query returns rows. Built-in assertions go in the table's `config` block (`nonNull`, `rowConditions`, `uniqueKey`, `uniqueKeys`). Write anything else as a separate `.sqlx` file with `type: "assertion"`.
