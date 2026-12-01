# dbt-shop feature map

One file per table a reader uses. Each check lives in `../checks/<feature>__<check>.sql`.

| feature | grain | checks |
| --- | --- | --- |
| [fct_orders](fct_orders.md) | one row per `order_id` | `grain`, `customer_id_nulls`, `reconcile_to_staging` |
| [fct_daily_revenue](fct_daily_revenue.md) | one row per `order_date` with a completed order | `grain`, `reconcile_to_orders`, `freshness` |
