---
name: principle-price-the-scan
description: "Apply before running or scheduling a query on a large table, and when a query's cost or runtime is a surprise. Estimate the bytes first, and explain the number after."
user-invocable: false
---

# Price the Scan

Estimate what a query reads before it runs. Use the engine's dry run, not a guess from the SQL. Name the partition and cluster filters that limit the scan, and the columns it reads.

After it runs, compare the actual bytes to the estimate. A gap means the filter did not prune, a view expanded, or a join read more than you thought. Find which, with evidence, as the **explain-the-number** principle skill asks.

Select only the columns you need. A scheduled query pays its cost on every run, so size it for the schedule, not for the single run.

The test: can you say how many bytes this reads, why, and what it would read with the filter removed?
