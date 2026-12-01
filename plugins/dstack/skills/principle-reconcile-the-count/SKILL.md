---
name: principle-reconcile-the-count
description: "Apply before declaring a pipeline change done, and when two numbers should agree. Compare counts and totals across layers and against the source."
user-invocable: false
---

# Reconcile the Count

A job that succeeds has not shown the data is right. Prove it with numbers. Compare row counts and the sum of a key measure between the source, each layer, and the final table, over the same window.

Expect differences and explain each one (filtered rows, late data, dedupe). An unexplained difference is the finding. A match from a check that could never fail, such as a table compared to itself or an empty window, proves nothing.

Keep the query and its output as the evidence, not a statement that it matched. This is how the **prove-it-works** principle skill applies to data.

The test: if the load silently dropped one percent of rows, would this check fail?
