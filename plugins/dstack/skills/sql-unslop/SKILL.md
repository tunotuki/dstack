---
name: sql-unslop
description: "Cut the AI tells and the smells from SQL without changing its result: named columns, CTEs instead of nested subqueries, no DISTINCT over a fan-out, explicit joins, stated NULL handling, and a run that proves the rewrite returns the same rows. Use for /sql-unslop, after writing or editing SQL or a dbt model, or before a SQL diff goes to review."
---

# SQL unslop

Edit SQL so a reader can trace it, without changing what it returns. Scan for the rules below, rewrite, then prove the result is unchanged. Prose around the SQL, such as a PR description or a model's description, goes through **unslop**.

Rule numbers are stable ids that other skills and reviews cite. A removed rule leaves a gap.

1. Name the columns a query returns. `select *` is allowed only in a CTE that reads one table or one `ref()` and passes it on, and only when a later select names the columns.
2. Name each step as a CTE. A subquery nested inside another subquery's `from` becomes a CTE with a name that says what its rows are.
3. Delete a CTE, a column, or a join that nothing downstream reads.
4. No `DISTINCT`, `GROUP BY` on every column, or `UNION` that only exists to undo a fan-out. Fix the grain where it breaks: aggregate the many side to the join key before the join, or filter with `exists`. Then the duplicates never appear. The **declare-the-grain** principle skill.
5. Write every join as `join ... on` with its condition. No comma joins. A cross join is written `cross join` and has a comment that says why.
6. Write a date, threshold, status, or ID literal once, in the CTE or variable that names it. A literal repeated in two places drifts.
7. Filter a partitioned table on the bare partition column, compared with a constant expression. Move arithmetic to the other side of the comparison, and use `>=` and `<` for a time range. On BigQuery, a function around the column prunes only when it is one of a listed set of built-ins, and a comparison with another column or a subquery's result prunes nothing, so the query scans every partition (BigQuery's page on querying partitioned tables). On a table partitioned by day, dry runs pruned for `date_add(col, ...)` and `date_trunc(col, month)` and scanned everything for `extract(month from col)`, a comparison with another column, and a subquery, and the subquery's real run read the full scan too. On DuckDB reading hive-partitioned Parquet, `explain analyze` (`Total Files Read`) showed that the bare column, `col + interval`, `date_trunc('month', col)`, `extract(month from col)`, and a subquery each read only the matching files, and a comparison with another column read every file. Which forms prune is each engine's own list. The bare column prunes on both, so write that, and check any other form on the engine at hand. Check the bytes with a dry run, through **cost-check**.
8. No `ORDER BY` in a view, a CTE, or a subquery unless a `LIMIT` or a window needs it. Order only the final result, and only when a reader needs the order.
9. Call one concept by one name, the one in `GLOSSARY.md`. Rename columns and CTEs that use a name the glossary lists under `_Avoid_`.
10. A comment says why, not what. Delete `-- join orders` above a join of orders. Keep the comment that says why a filter excludes test accounts.
11. Cast explicitly. A join or a comparison between a string and a number, or a date and a timestamp, relies on an implicit conversion that differs between engines. On DuckDB, a comparison of a string column with a number column casts the string to the number: `'01'` matches `1`, and one non-numeric string fails the whole query with `Could not convert string 'abc' to INT32`. A date compared with a timestamp becomes midnight of that day.
12. State what a NULL does wherever it can arrive: a join key that is null matches nothing, `count(column)` skips nulls and `count(*)` does not, `<>` and `not in` drop rows whose value is null, and `not in` over a list that holds a null returns no rows.
13. `UNION ALL` unless removing duplicates is the point. Then say so in a comment, and see rule 4.
14. A `left join` whose right table is filtered in `WHERE` is an inner join. Put the condition in `on`, or write `inner join` if that is the intent.
15. A window that picks one row per key, as in `row_number() over (partition by key order by updated_at)`, orders by columns that are unique within the key. A tie lets two runs pick different rows. Add a tiebreaker column.

## Prove the result did not change

A prose edit cannot change a fact. A SQL edit can. Every rewrite runs before and after on the same data:

1. Run both versions where the data has the rows that break SQL: nulls in keys and amounts, a key with several rows on the many side, a row with no match, a cancelled or test row. Development data or a sample is enough. Never production writes.
2. Fill [`references/same-result.sql`](references/same-result.sql) with the two queries and their column list, and run it. It counts the rows only one side returns, duplicates included. For a dbt model, compare the compiled SQL (`dbt compile`) of both versions, or build both into development schemas and compare the tables.
3. `ok` is 1: the rewrite ships. Quote the row.
4. `ok` is 0: the rewrite changed the result. Undo it, or decide that the old result was wrong. A changed result is a behavior change, not a cleanup. It goes through **test-first-data**, with a test that fails on the old SQL.

Fixing rule 4 is where this step matters most. Deleting a `DISTINCT` over a fan-out changes the result. Moving the grain fix to the join keeps it.

## Worked example

On the dbt-shop fixture, this query sums shipping fees per customer over completed orders. It has a comma join (rule 5), a nested subquery (rule 2), a `DISTINCT` that undoes the fan-out of orders to lines (rule 4), a comment that restates the code (rule 10), and an `ORDER BY` nobody reads (rule 8).

```sql
-- get shipping per customer
select customer_id, sum(shipping_fee) as shipping
from (
  select distinct o.order_id, o.customer_id, o.shipping_fee
  from dev.stg_orders o, dev.stg_order_lines l
  where o.order_id = l.order_id and o.status = 'completed'
)
group by customer_id
order by customer_id
```

The rewrite keeps one row per order by filtering with `exists`, so no duplicate is made and none needs removing:

```sql
with completed_orders as (
  select order_id, customer_id, shipping_fee
  from dev.stg_orders
  where status = 'completed'
)

select
  completed_orders.customer_id,
  sum(completed_orders.shipping_fee) as shipping
from completed_orders
where exists (
  select 1
  from dev.stg_order_lines as order_lines
  where order_lines.order_id = completed_orders.order_id
)
group by completed_orders.customer_id
```

`same-result.sql` on DuckDB, measured in dstack's CI:

```text
rewrite                         before_rows  after_rows  only_in_before  only_in_after  ok
exists                          4            4           0               0              1
inner join, DISTINCT deleted    4            4           2               2              0
left join, keeps o05            4            4           1               1              0
```

Deleting the `DISTINCT` and keeping the join charges each fee once per line, so two customers change. The comma join is an inner join, so the old query drops order `o05`, which has no lines. Keeping `o05` changes one customer's total. That may be the right number, but it is a behavior change: ask whether an order without lines should count, and change it through **test-first-data**, not here.

## Reply

List the rule numbers applied, with the line each changed, and quote the `same-result.sql` row. Name each rewrite you did not make because it changed the result, with the rows it moved.
