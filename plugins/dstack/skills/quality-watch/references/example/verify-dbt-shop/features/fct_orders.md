# fct_orders

## Sub-features

- One row per order, keyed by `order_id`, with `customer_id`, `order_date`, and `status`.
- `lines_amount` is the sum of `quantity * unit_price` over the order's lines. An order with no lines has 0.
- `shipping_fee` is the order's fee, charged once per order.
- `order_total` is `lines_amount + shipping_fee`. Its sum over all orders equals the line amounts plus the shipping fees in staging.

## How to get to it (user POV)

`dbt build` builds it from `stg_orders` and `stg_order_lines`, which read the seeds `raw_orders` and `raw_order_lines`. Its model contract is enforced, and `order_id` has a `unique` data test. `fct_daily_revenue` reads it.

## Driving it with verify.py

```shell
python .claude/skills/verify-dbt-shop/scripts/verify.py drive fct_orders
```

- `grain`: 6 rows, no null and no repeated `order_id`.
- `customer_id_nulls`: no order without a customer.
- `reconcile_to_staging`: the sum of `order_total` equals the staging line amounts plus the staging shipping fees, with a gap of 0.

## Gotchas

- The `unique` test passes when an order's shipping fee is counted once per line, so a green build does not prove the totals. `reconcile_to_staging` is the check that catches it: on the shipped model it fails with a gap of 2100, the extra fees of the two orders with more than one line.
- Order `o05` has no lines. A join that drops it lowers the target total by 300, and `reconcile_to_staging` reports that as a gap of -300. `o05` falls on the newest day, so `fct_daily_revenue`'s `freshness` check fails in the same run, with 1400 of the day's 1700.
