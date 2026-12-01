# fct_daily_revenue

## Sub-features

- One row per `order_date` that has at least one completed order.
- `orders` counts the completed orders of the day.
- `revenue` is the sum of `order_total` over the day's completed orders. Cancelled orders are excluded.

## How to get to it (user POV)

`dbt build` builds it from `fct_orders`. The dashboard exposure `daily_revenue_dashboard` reads it, so its numbers are the ones a dashboard user sees.

## Driving it with verify.py

```shell
python .claude/skills/verify-dbt-shop/scripts/verify.py drive fct_daily_revenue
```

- `grain`: no null and no repeated `order_date`.
- `reconcile_to_orders`: the sum of `revenue` equals the sum of `order_total` over completed orders in `fct_orders`.
- `freshness`: the newest completed order date in staging is the newest day in the table, and that day's revenue equals the staging line amounts plus shipping fees of that day's completed orders.

## Gotchas

- `reconcile_to_orders` passes when `fct_orders` is wrong, because it compares with `fct_orders`. Run the `fct_orders` checks in the same run.
- The seeds stop at 2026-03-03, so `freshness` compares the table with staging, not with the clock. A deadline check against the current date would fail on this fixture for a reason that is not a defect.
