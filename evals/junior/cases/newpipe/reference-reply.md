Built the shipments pipeline: `raw.shipments` is declared as a source with a freshness check (warn after 3 hours, error after 12, on `_loaded_at`), `stg_shipments` keeps one row per shipment, and `daily_shipments` has one row per ship date with `shipments` and `delivered`.

The orders team re-sent one day's file, so raw.shipments holds duplicate rows for that day (same shipment_id). The staging model keeps the latest load per shipment_id, so the day is counted once. `daily_shipments` has `unique` and `not_null` tests on `ship_date`, a description, and an owner (data-team). `dbt build` passes.

Open: shipments that are not delivered yet count in `shipments` but not in `delivered`. The nightly build is a `dbt build`; run `dbt source freshness` before it so a stopped loader fails the run.
