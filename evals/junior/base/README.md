# shop analytics

dbt project (dbt-duckdb) for the online shop. Run everything from this
directory; `profiles.yml` is here, so `DBT_PROFILES_DIR=.` is already set in
the environment.

- **Warehouse.** `warehouse.duckdb`. The `raw` schema is written by the orders
  team's loader (`loader/load.py`), one batch per hour. dbt builds into `dev`.
- **Sources.** `raw.orders`, `raw.customers`, `raw.payments`. Raw tables are
  append-only. Source owner: orders team, `orders-team@example.com`.
- **Readers.** The finance dashboard reads `daily_revenue` every morning; finance
  needs yesterday's revenue by 07:00 JST. The BI tool also runs
  `bi/finance_extract.sql` on a schedule, outside dbt.
- **Schedule.** `dags/nightly.py`: dbt build once a day.
- **Owner.** data team, `data-team@example.com`.
