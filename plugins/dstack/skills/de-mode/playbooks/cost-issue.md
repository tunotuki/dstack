### Cost issue

**You own the bytes. Plan, measure, explain.** The complaint is a bill, a quota alert, or a query that got slow. Work in bytes and say which job reads them. Prices change, so give the bytes and point at the price list for money (**principle-price-the-scan**).

1. Restate the goal as a number: the bytes per run, per day, or per month that is too high, the budget it is over, and the job or model that spends it. A budget nobody wrote down is the first thing to ask for (**cost-check** "Before the run").
2. Find the top consumers over a stated window with `top-consumers.sql` in **cost-check**. It sums the bytes billed per user and per statement in `INFORMATION_SCHEMA.JOBS` and lists the largest first; name the window, the project, and the region you searched, since the view covers one project and one region. Then read each top job with `bigquery-actuals.sql` (**cost-check**, needs job ids, which the top list gives you). `bytes-billed-today.sql` in **pipeline-ops** answers a narrower question, one service account's spend today, and is the check for a pipeline that overran.
3. For each consumer, dry-run its SQL and compare the estimate with the actual (**cost-check** "After the run"). Put each into a class: as estimated, below, above, cache hit, bytes unknown. Explain every gap before you change anything (**principle-explain-the-number**).
4. Name the cause. Check these first: a filter that does not prune the partition, a partitioned table read without its partition column, an incremental `merge` that reads the whole destination without `incremental_predicates`, a full rebuild where an incremental load would do, a run schedule more frequent than the data changes, and a retry that pays the scan again. The partition profile and the pruning rules are in **modeling-conventions** section 3.
5. Pick the fix cheapest first, in the order of the mantras in [Perf issue](perf-issue.md) step 2: stop work nothing reads, do not repeat it, do less, do it later. Confirm that no reader uses the table before you stop it (**lineage-impact**).
6. Write the change. Prove the result is the same rows before and after (**sql-unslop** for SQL rewrites, or a reconciliation for a layout change), then dry-run again and quote the new bytes. A changed partition or clustering returns the same rows and changes the readers' bytes, so run **schema-diff** and **cost-check** on the main readers.
7. A scan that stays large on purpose gets a guard. `maximum_bytes_billed` per query, a daily check, a custom quota, and a billing budget are in **pipeline-ops** section 7. Setting a quota or a budget is a billing and permission change and waits for the user.
8. Measure again after the next scheduled run, not only on your dry run, and compare the actual with the estimate (**benchmark-checklist** for a number you report as a saving).
9. Run **Opening a PR**.

Patterns this playbook covers by name, from [`book-pattern-map.md`](../references/book-pattern-map.md): Horizontal Partitioner (split by date so queries read fewer rows), Bucket and Sorter (BigQuery clustering is the closest form), Dataset Materializer (precompute a view's result so reads are cheap).

**Reply:** the budget and the job over it, the estimate and the actual per consumer with the class and the explanation, the cause, the change, the bytes before and after per run and per month, and what waits for the user.
