---
name: principle-rerun-safely
description: "Apply when writing a load, transform, or schedule that retries, overlaps, or backfills. The table converges to the same rows however many times it runs."
user-invocable: false
---

# Rerun Safely

Design every write so that running it twice leaves the table in the state running it once would. Derive the write from the key and the time window it owns, not from what the last run meant to do. This is the **make-operations-idempotent** principle skill applied to tables.

Replace a whole partition, or merge on a declared key. Do not append a window that a retry can repeat. A job that deletes and then inserts needs one transaction, or a swap into place, so a crash between the two leaves the old rows.

Anything a run leaves behind (a staging table, a half-loaded partition, a claimed batch) must be recognizable as stale by the next run.

The test: what happens if the scheduler fires this twice, or fires it after a crash at each step? If the row count changes, add the key or the replace.
