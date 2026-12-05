---
name: lineage-impact
description: "Find what a data change breaks downstream before it ships, beyond the models dbt knows about, and prove the one fact it is safe because of with a real query instead of a writeup. Use for 'what reads this table', 'what could this change break', a schema or logic change to a table others read, a schema-diff with breaking rows, or /lineage-impact."
---

# Lineage impact

Find what a change to a table or model breaks somewhere else, before it ships. Listing the dbt children is not the job. `dbt ls` does that in a second. The job is the readers dbt does not know about, and the proof that the readers it does know about still get the right rows.

Companion to **schema-diff**, which says which columns changed, and **test-first-data**, which proves the model's own logic.

## Don't trust your own writeup

A lineage writeup that sounds right is worthless. It reads as convincing whether or not it is true. Find the one or two facts the change's safety depends on, and prove them by running a query.

### How sure are you

For each fact the change's safety depends on, get it as far down this list as is cheap, and say where it stopped.

1. You said so. Worthless on its own.
2. You pointed at the line. A model's SQL, a dashboard's query, a DAG's task, by file and line.
3. You walked the reader. You followed each downstream path and showed none of them reads the changed column or rows.
4. You ran it. A dry run that compiles every reader against the new schema, or a query that compares a reader's output before and after the change and shows exactly which rows move.
5. You reproduced it in the real consumer. The dashboard or job ran on the development build and showed the expected numbers.

## Steps

1. **Read the change.** The model diff, the schema-diff output, and what the change does to rows, not only columns: a filter, a join, a grain, a definition.
2. **List the readers dbt knows.** `dbt ls --select <model>+ --resource-type model exposure` lists every downstream model and the exposures (dashboards, applications, notebooks) declared on them. In CI, `--select state:modified+ --state <prod-manifest-dir>` gives the changed models and everything below them. See [dbt.md](references/dbt.md).
3. **Look where dbt stops.** dbt sees only what is declared in the project. Check, for the changed table and columns:
   - BI tools that query the table directly, their extracts, and their calculated fields.
   - Scheduled queries, notebooks, and ad hoc SQL that other teams run.
   - Other repositories and dbt projects that read it as a source.
   - DAGs and scripts that name the table in a string.
   - Views, authorized views, and external tables built on it.
   On BigQuery, `INFORMATION_SCHEMA.JOBS` records the tables each query job read, but only for jobs run in the project you query it in, in one region (the JOBS reference: "all BigQuery jobs in the current project", resource scope Project level). A BI tool, a scheduled query, or another team that reads the table from its own project is billed and logged there, so it is missing from this project's view, and those are the readers this step is for. [bigquery-readers.sql](references/bigquery-readers.sql) lists who read a table from one project over the last days. To see readers in other projects, run it in each project that might read the table, or, with `bigquery.jobs.listAll` on the organization, against `INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION`, which covers every project in the organization but has no `query` column. The single-project query ran in a sandbox: a read of another project's table (`bigquery-public-data`) was logged in the project that ran it, and reading the table owner's `INFORMATION_SCHEMA.JOBS` was denied without `bigquery.jobs.listAll` there. The organization form was not run (the sandbox had no organization permission). Readers outside the organization, cache hits, and anything older than the retention stay invisible. Report which projects and region you searched, call the result the readers found there, and keep the dbt graph as the part of it you can test.
4. **Find the one fact it is safe because of.** Most data changes are safe because of one fact, like "the fix changes only orders with more than one line" or "no reader selects `customer_id`". Spend your time there, not on a list of maybes.
5. **Prove the fact with a query.** Build the change into a development schema beside the current build. For each reader that matters, lower both builds to one row per key with the measure the reader shows, and compare them with definition-grill's [compare-definitions.sql](../definition-grill/references/compare-definitions.sql). Every row outside `same` must be a row you predicted. A row you did not predict is the finding.

   In dstack's test project, fixing a shipping fee counted once per line changes `fct_orders` and the daily revenue model below it:

   ```
   fct_orders         amount_differs  2 rows  gap 2100   same  4 rows
   fct_daily_revenue  amount_differs  2 rows  gap 2100   same  1 row
   ```

   The two changed orders are exactly the orders with more than one line. That proves the claim "only multi-line orders move", and disproves "nothing downstream changes".
6. **For a big or wide change, run it as an `arena`.** Ask more than one model the same question and merge the answers.

## What to hand back

- **What it does.** The change to columns and to rows, including the part the diff does not show.
- **The one fact it is safe because of.** State it, say which step of the list you got it to, and show the query and its output. If you could not prove it, write unproven.
- **Readers.** Each reader that sees a change: what it shows, which rows or columns move, and whether that is intended. Include the readers outside dbt, with how you found them.
- **Cleared.** Readers you checked and why they are unaffected.
- **Before you merge.** The cheapest check that catches the real break, such as the comparison query, a `dbt build --select state:modified+` with breaking changes as errors, or a dashboard refresh on the development build.

Write it through `unslop`, cite real files and queries, and strip anything private before it goes anywhere public.
