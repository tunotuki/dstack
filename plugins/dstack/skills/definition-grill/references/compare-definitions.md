# Compare two definitions

Use this when two definitions of one metric disagree, or when an implementation disagrees with `METRICS.md`. The output names each class of difference with its row count and amount on each side. Attribute each class to a condition in the SQL afterwards.

## 1. Lower each definition to a shared key

Rewrite each definition as a SELECT that returns exactly three columns, one row per key:

| column | holds |
| --- | --- |
| `metric_key` | The finest key both definitions can be traced to, such as an order id or an invoice line id. |
| `period` | The date or period that definition assigns the row to, after its own time basis and time zone. |
| `amount` | The value that definition counts for the row, after its own refunds, currency, and sign rules. |

Keep each definition's own filters, joins, and expressions. The lowering only removes the final aggregation. Express amounts in integer minor units, or round both sides to the same scale, so that floating point noise does not create differences.

Check the lowering before comparing. Sum `amount` by `period` for each lowered SELECT and compare it with that definition's own output for a few periods. They must match exactly. A mismatch means the lowering changed the definition. Fix it before going on.

When you compare over a sample window, do not cut each lowered SELECT by its own `period`. A row that one definition dates inside the window and the other dates outside it then shows up as `only_in_a` or `only_in_b` instead of `period_differs`. Cut by key instead: keep every key that has a row in the window on either side, and take all of that key's rows from both. If you do cut by period, suspect a difference in time basis first for an `only_in_*` row at the edge of the window.

## 2. Check the keys

Put the two SELECTs in place of `{{definition_a}}` and `{{definition_b}}` in [check-keys.sql](check-keys.sql) and run it. It lists every key that appears more than once, and any null key, on either side. It must return no rows. A duplicate key would fan out the comparison join and invent differences. Fix the lowering, usually by aggregating to the key, and run it again.

## 3. Compare

Put the same two SELECTs into [compare-definitions.sql](compare-definitions.sql) and run it. It joins the two on `metric_key` with a full outer join and returns one row per class of difference:

| difference | meaning |
| --- | --- |
| `only_in_a` | Definition A counts the key and B does not. |
| `only_in_b` | Definition B counts the key and A does not. |
| `period_differs` | Both count it, in different periods. |
| `amount_differs` | Both count it in the same period, with different amounts. |
| `same` | Both count it the same way. |

A row lands in the first class that applies, in the order above. A `period_differs` row can also differ in amount, and its `amount_gap` shows that.

To list the rows of one class, replace the final SELECT of `compare-definitions.sql` with:

```sql
select * from compared where difference = 'only_in_b' order by metric_key limit 20
```

The SQL uses `full outer join`, `is distinct from`, and `coalesce`. If your engine lacks `is distinct from`, compare with `<>` and handle nulls with `coalesce` on both sides.

## 4. Attribute and report

For each class other than `same`, read both definitions' SQL and name the condition that puts those rows there, such as a status filter, a refund subtraction, a different date column, or a missing join. Prove it on two or three listed rows by showing the column values that trigger the condition. Then report one table:

| difference | rows | amount A | amount B | gap | cause in the SQL |
| --- | --- | --- | --- | --- | --- |

Every row with a nonzero row count needs a cause. When the gaps do not sum to the difference of the two totals, the lowering or the key check is wrong.
