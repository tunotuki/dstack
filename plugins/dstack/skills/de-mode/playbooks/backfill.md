### Backfill

**You own the window and the log. Plan, dry-run, then wait.** A backfill rewrites history on purpose (**principle-backfill-on-purpose**). It is a separate operation with a stated window, a dry run, one checked partition, and bounded batches that resume. The real run waits for the user.

1. Restate the goal. Name the table, the reason the history is wrong, and the change that caused it: a fixed bug (**Incident**), a changed definition (**Metric change**), a new column (**Schema change**), or late rows older than the lookback.
2. Check that the model reruns safely (**principle-rerun-safely**): replacing a partition or merging on a key leaves the same rows after any number of runs. A model that does not is fixed first, or the backfill doubles rows.
3. Set the window. Find the first and last failing period with `compare-periods.sql` from **ingest-patterns** "Find the rows a load missed", or take the periods the change touches. Write the window down.
4. Price it with **cost-check**: the dry-run bytes for one period times the number of periods, against the scan budget. Over budget does not run without the user's word.
5. Run the window in a development dataset first, or a sample range, and compare it with what you expect. Reads, dry runs, and development runs proceed without asking.
6. Open the log before the first batch, per **ingest-patterns** "Backfill", at `docs/backfills/<model>-<first period>.md`, with one row per period: command, source keys, target rows, ok, checked at.
7. Stop and ask the user. Give the window, the bytes, the log path, the order of the batches, and the two production steps you will take once they agree: a table snapshot with an expiration (**data-delivery** section 7) and stopping any schedule that can write the same partitions. The snapshot, the pause, and the real run on a production dataset are all pauses in Autonomy; none of them happens before the user agrees.
8. After the user agrees, take the snapshot and write its name in the log. Stop the schedules that can write the same partitions, so a run cannot overlap the backfill, and write which ones in the log.
9. Run one period, run its check, and write its row. Then run bounded batches, a week or a month each, and log each period after its check. A stopped run leaves a log that says which periods are done and verified.
10. Rebuild the readers over the same window (`--select <model>+` with the same flags). Run **lineage-impact** when the numbers move, so each reader's change is one you predicted.
11. Reconcile the window against its source (**principle-reconcile-the-count**) and quote the totals before and after. Resume the schedule, and let the snapshot expire only after the readers agree.
12. Run **Opening a PR** for the code and the log.

Patterns this playbook covers by name, from [`book-pattern-map.md`](../references/book-pattern-map.md): Checkpointer (record progress so a failed run resumes), Data Overwrite (replace a partition so a rerun yields the same rows), Dynamic Late Data Integrator (reprocess only the periods that received late rows).

**Reply:** the window and why, the model's rerun check, the estimated and actual bytes, the log path with the periods done, the reconciliation before and after, and what is still waiting for the user.
