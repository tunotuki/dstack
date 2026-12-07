### Schema change

**You own the migration order. Plan, diff, prove.** The change is an added, renamed, retyped, or removed column, a changed grain or key, a changed partition or clustering, or a replaced table. Read the built schemas, not the diff of the SQL.

1. Restate the goal and name the change in one of those terms. A change to the grain or the key, or two plausible layouts, goes to `architect` for both candidates before any SQL. Name the grain and the key of the table before and after (**principle-declare-the-grain**).
2. Build the before and the after side into separate development datasets. Never build the change into the production schema to compare it.
3. Run **schema-diff** on both builds. It returns one row per difference and says whether it breaks readers, breaks writers, changes cost, or is additive. Keep the table.
4. Run **lineage-impact** for every row that breaks readers. Find the readers dbt does not see: BI extracts, scheduled queries, DAGs that name the table in a string, views, external tables, other projects. Prove the one fact the change is safe because of with a query.
5. Order the change by **principle-expand-then-contract**. Add the new column or table beside the old one, move every reader and write down the date each moved, then remove the old one in a later change. For a contracted model that readers outside dbt use, ship the break as model versions with a deprecation date (**data-delivery** section 5).
6. An incremental model sets `on_schema_change: fail`. The run that adds a column is an expand step: use `append_new_columns` for that run or rebuild, and know that rows written before it hold null until a **Backfill** fills them (**ingest-patterns** "Set on_schema_change").
7. Write the check for the new shape first with **test-first-data**: the contract, the key's `unique` and `not_null`, and a unit test for any logic that moved.
8. A changed partition or clustering returns the same rows and changes the bytes. Run **cost-check** on the main readers, and note that `require_partition_filter` breaks every reader and test that has no partition filter.
9. Make dbt's own check an error in CI: `dbt build --select state:modified+ --defer --state <before-manifest-dir> --warn-error-options '{"error": ["UnversionedBreakingChange"]}'`. Without the option, an unversioned model's break exits 0.
10. Before any production write that rewrites a table, take a table snapshot with an expiration (**data-delivery** section 7) and write its name in the change. The production write and its snapshot wait for the user's approval.
11. The contract step, the drop of the old column or table, and every deploy are production changes and wait for the user. Retire a replaced table with **data-delivery** section 8, because dbt never drops it.
12. Run **Opening a PR**.

Patterns this playbook covers by name, from [`book-pattern-map.md`](../references/book-pattern-map.md): Schema Compatibility Enforcer (block a change that breaks readers), Schema Migrator (move a dataset and its readers to the next schema), Proxy (readers keep one stable name while the version behind it moves).

**Reply:** the change, the schema-diff table, each reader reached and the date it moves, the order of the steps, the dry-run bytes if the layout changed, and which steps wait for the user.
