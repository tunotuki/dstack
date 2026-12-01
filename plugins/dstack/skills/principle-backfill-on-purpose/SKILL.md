---
name: principle-backfill-on-purpose
description: "Apply when recomputing history, whether for a new column, a fixed definition, or a late correction. A backfill is its own operation with a window, a dry run, and a check."
user-invocable: false
---

# Backfill on Purpose

Treat a backfill as a separate operation from the daily run. State the window (first and last partition), the tables it rewrites, and what reads them while it runs.

Dry-run first and count the rows and bytes it will touch. Run one partition and check it against the source before the range. Run the range in bounded batches that can each be repeated (the **rerun-safely** principle skill), so a failure resumes instead of restarting.

Decide how late and restated data flows through. If a downstream table snapshots a value, say whether the backfill changes the snapshot.

The test: could you stop this halfway, and say exactly which partitions are done and verified?
