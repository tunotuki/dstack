---
name: incident-triage
description: "Find where a data incident starts: a number that disagrees with another, a table that is late, a job that failed, or rows that went missing. Reproduces the number, measures it at every layer from source to reader, names the first layer where it changes, and hands the cause to the skill that fixes it. Use for /incident-triage, \"the dashboard is wrong\", \"the numbers don't match\", \"the table is stale\", or a failed pipeline run whose cause is unknown."
---

# Incident triage

Find the first place the data went wrong, with a measurement at every step, before anyone changes SQL. This is the bug-fix playbook for data: reproduce, binary-search with runtime evidence, and ship no fix the evidence does not justify. The **fix-root-causes** principle skill says where the fix goes, and the **reconcile-the-count** principle skill says what a measurement is.

This skill finds and attributes. It does not fix. It hands the fix to the skill that owns it, and the incident is not closed until section 6 is done: a source that stopped gets a freshness check. Writes stay where de-mode's Autonomy puts them: reads, dry runs, and builds in a development dataset proceed, and anything that writes to production waits for the user.

## 1. Write the symptom as numbers

Before any query, write down:

- The number that looks wrong, where the reader saw it (the dashboard, report, or table and the filter on it), and when.
- The number the reader expected and where that one comes from. "It should be higher" is not an expected number. Ask for the other report, or the count the reader trusts.
- The slice: the date, period, segment, or key the two numbers cover.

Then reproduce the wrong number with a query against the table the reader's tool reads, with the reader's filters. Quote the query and its result. If your query does not return the number the reader saw, that gap is the first finding: a filter in the BI tool, a cache, a time zone, a row-level access policy that shows the reader different rows. Settle it before going further.

## 2. Name the kind of incident

| kind | first measurement |
| --- | --- |
| A number differs from another number | The quantity at every layer (step 3). |
| A table is late or stale | The newest period at every layer, and when each layer's job last succeeded. The first layer whose newest period lags the one before it is where to look. quality-watch's [freshness check](../quality-watch/references/checks/freshness.sql) compares two layers by the content of the newest period. |
| A job failed | The first failing node in the run, in dependency order, not the last line of the log. For dbt, `target/run_results.json` lists each node's `status` and `message`. Rebuild that node alone in development (`dbt build --select <node>`) to reproduce the failure. A permission error names the permissions layer. |
| Rows are missing | The row count at the same grain at every layer, with the same filters. |

## 3. Measure every layer

List the path the number travels, from the source system to the reader: ingestion tables, staging, intermediate models, marts, and the BI layer's own calculations. For dbt, `dbt ls --select +<model>` lists the models upstream of the reader's model. Add what dbt does not see: the extract or calculated field in the BI tool, a scheduled query, a view.

Choose a quantity that must arrive unchanged at every layer for the slice: the amount, or the row count where every layer has the same grain. Where the grain changes, use an amount, because a count changes when rows aggregate and a sum does not. Measure it at each layer with the same filters, written once per layer in the layer's own column names. Put the measurements into [`references/layer-bisect.sql`](references/layer-bisect.sql) and run it. The row with `first_divergence` 1 names the boundary where the number changed.

With more than five layers, measure the middle first and halve the path that holds the divergence, the way a bisect does. Each measurement is a query, so a short path can be measured whole.

A divergence at a boundary where the layer is supposed to change the number (a filter for test accounts, a currency conversion) is not the incident yet. Measure the next layer with that change applied to both sides.

## 4. Attribute the rows

At the first diverging boundary, lower both sides to one key, period, and amount per row, and run definition-grill's [comparison](../definition-grill/references/compare-definitions.md). The class of each moved row points at a mechanism:

- `only_in_a` or `only_in_b`: a filter or a join dropped or added the rows.
- `amount_differs` on keys that have several rows below: a fan-out at a join. Check with **declare-the-grain**.
- `period_differs`: a time zone, a date basis (ordered or invoiced), or a late-arriving row.

Name the rows and the mechanism, and confirm the mechanism by reading the layer's SQL at the line that does it.

## 5. Name the cause and hand it over

| cause | evidence | goes to |
| --- | --- | --- |
| ingestion | the source table already differs from the system it copies | the owner of the load. Check the source system's own count first. |
| transform | a model's SQL changes the quantity when it should not | **test-first-data**: a test that fails on the rows you named, then the fix |
| definition | both numbers are right under different definitions | **definition-grill**. Nothing in the pipeline changes until the definition is settled. |
| BI | the warehouse number is right and the tool's calculation or filter changes it | the dashboard owner, with both numbers |
| permissions | the number differs by who reads it, or a job fails on access | the dataset's owner. Do not grant access yourself. |
| freshness | a layer's newest period lags its source, or its job has not run | the schedule or the failing job, and the freshness check in section 6 |

A fix in the layer where the number surfaced, such as a filter in the mart for rows a staging model should never have produced, is not a fix. Repairing the history after the fix is a backfill. It goes through the **backfill-on-purpose** principle skill and waits for the user before it writes.

## 6. Close the gap that let it through

Naming the cause is not the end of the incident. When the cause is a **source that stopped** (the newest row in an ingestion table is older than its promise, or the load job has not run), adding a freshness check on that source is a required step of the fix. Do not close the incident, report it fixed, or hand it back without it, even when the user asked only why the number is wrong.

1. Find the load column that says when each row arrived (`loaded_at`, `_ingested_at`), and the longest age the readers can accept. Ask the user for the threshold when the schema and the docs do not state it.
2. For dbt, declare it on the source: `loaded_at_field` plus `freshness: {warn_after: ..., error_after: ...}` under the source table in its `sources` YAML. Then run `dbt source freshness --select source:<source>.<table>` and quote the output. On the stopped data it must exit non-zero. A check you did not see fail on the stopped source is not proved.
3. Outside dbt, or where the project already has a `verify-<pipeline>` or watch skill, add an age check with **quality-watch**'s [age.sql](../quality-watch/references/checks/age.sql) instead.
4. Check every source, not only the one that stopped, when none has a freshness check. Say which you left alone.

A freshness check between two layers does not count: it still passes when neither layer receives rows. The check goes on the source. When the user will not allow the edit, or the project has no place to put it, say so in the reply as an open item. Do not skip it silently.

Other causes close their gap through **test-first-data** (a transform), **definition-grill** (a definition), or the owner you handed it to.

## Worked example

On the dbt-shop fixture, a reader says the dashboard shows 8700 revenue for 2026-03-02, and the finance report says 7100. The measurements for completed orders on that day, run on DuckDB in dstack's CI:

```text
step  layer              amount  gap   diverges  first_divergence
1     raw                7100                    0
2     stg                7100    0     0         0
3     fct_orders         8700    1600  1         1
4     fct_daily_revenue  8700    0     0         0
```

The comparison of `stg` and `fct_orders` per order for that day puts one order in `amount_differs`, `o04`, with a gap of 1600. `o04` has three lines and an 800 shipping fee, and `fct_orders` sums the fee once per line. The cause is in the transform layer, so it goes to **test-first-data**, which writes the unit test that fails with the fee charged three times.

## Reply

Give the symptom as two numbers with their sources, the layer path with each measurement, the first diverging boundary, the rows that moved and their mechanism, the cause with its evidence, and the skill or owner it went to. For a stopped source, add the freshness check and the output showing it fail on the stopped data. Name every layer you could not measure, such as a BI calculation you could not read, and say the divergence could sit there.
