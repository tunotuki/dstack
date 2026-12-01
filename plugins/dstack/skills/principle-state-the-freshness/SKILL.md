---
name: principle-state-the-freshness
description: "Apply when a table has a consumer with a deadline, or when data arrives late or is corrected after the fact. Write down how fresh it must be, and check it."
user-invocable: false
---

# State the Freshness

For each table with a consumer, write how fresh it must be and by when, and how late or corrected data is handled (a lookback window, a restatement, a cutoff).

Put the promise in a check that fails when the newest partition is older than allowed. Check the partition's content, not that a job ran.

Late data needs a stated place to land. If it cannot be absorbed, say which reports will be wrong and for how long.

The test: if the source stops sending data tonight, what tells you, and when?
