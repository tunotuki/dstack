---
name: schema-diff
description: "Compare a table's columns before and after a change (names, types, nullability, partitioning, clustering, order), classify each difference by what it breaks, and gate the change on dbt's contract check. Use before merging a change to a model or table that something else reads, when a PR renames, retypes, or drops a column, or for /schema-diff."
---

# Schema diff

Find every column-level difference a change makes to a table, mechanically, and say which readers or writers each one breaks. Read the built schemas, not the diff of the SQL. A cast, a `select *`, or a changed upstream column moves a table's schema without touching its model file.

## Steps

1. **Build both sides in a development target.** The before side is the current production schema or a build of the main branch. The after side is a build of the change in a separate schema or dataset. Never build the change into the production schema to compare it.
2. **Snapshot both.** Run [snapshot-duckdb.sql](references/snapshot-duckdb.sql) or [snapshot-bigquery.sql](references/snapshot-bigquery.sql) for each side, narrowed to the tables the change builds. Both return the same seven columns.
3. **Diff.** Put the two snapshot SELECTs into [schema-diff.sql](references/schema-diff.sql) and run it. It returns one row per difference with its impact. No rows means the schemas match.
4. **Run dbt's own check** when the model has an enforced contract. Compare against the manifest of the before build, and make the breaking change an error:

   ```bash
   dbt build --select state:modified+ --defer --state <before-manifest-dir> \
     --warn-error-options '{"error": ["UnversionedBreakingChange"]}'
   ```

   For an unversioned model, dbt reports a removed column, a changed type, or a removed constraint as a warning and still builds it with exit code 0. Without the option the check never fails CI. dstack's test project shows both outcomes on dbt Core 1.12.7, with dbt-duckdb and with dbt-bigquery 1.12.4. A versioned model fails the build instead (exit code 2, `Breaking change to contract Error in model <name>`) even without the option. That ran on dbt-duckdb; dbt-core 1.12.7 raises it as `ContractBreakingChangeError` (`contracts/graph/nodes.py`).
5. **Hand every reader-breaking row to lineage-impact.** It finds the readers of that column, including the ones grep misses. Report the diff table and, for each breaking row, the readers it reaches.

## What each difference breaks

| change | impact | why |
| --- | --- | --- |
| `column_removed`, `table_removed` | `breaks_readers` | Every query that names the column or table fails. A rename shows up as one removed and one added column. |
| `type_changed` | `breaks_readers` | Readers compare, join, cast, and extract with the old type. A widening such as `INT64` to `NUMERIC` can still break a join key or an extract. Clear it only with lineage-impact's proof. |
| `became_nullable` | `breaks_readers` | Readers that assume a value (a join key, a sum, a `not_null` test downstream) now see nulls. |
| `became_required` | `breaks_writers` | Loads that write a null now fail. Readers are unaffected. |
| `partitioning_changed`, `clustering_changed` | `changes_cost` | Results are the same. Scans that pruned on the old column read more. Run **cost-check** on the main readers. |
| `position_changed` | `breaks_positional` | Only readers that use position: `select *` into a contracted table, `insert ... select *`, extracts read by column index. |
| `column_added`, `table_added` | `additive` | Safe for readers that name columns. Positional readers still see the new column. |

A breaking row is a reason to change the plan, not to stop. Ship it in the order of the **expand-then-contract** principle skill. Add the new column beside the old one, move the readers, then remove the old one in a later change, so each step's diff is `additive` until the last. Give the user the readers and the date each moved before the removal.

## Limits

- The snapshot compares top-level columns. On BigQuery, a change inside a `STRUCT` shows as a `type_changed` on the whole column. Read `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` for the nested field: it has one row per `field_path`, such as `address.zip`, with its own `data_type`.
- Table options are outside the snapshot: partition expiration, `require_partition_filter`, and labels. Turning on `require_partition_filter` breaks every reader without a partition filter. Read them from `INFORMATION_SCHEMA.TABLE_OPTIONS`; turning on `require_partition_filter` left the snapshot diff empty on BigQuery.
- Column names are compared exactly. On a platform where names are case-insensitive, a case-only rename shows as removed and added.
- Both snapshots must be readable from one query. On BigQuery, the two datasets must share a location, or run each snapshot separately and compare the results elsewhere. The query against two locations fails with `Access Denied: Table <project>:<dataset>.INFORMATION_SCHEMA.COLUMNS ... or perhaps it does not exist`, which names neither location.
