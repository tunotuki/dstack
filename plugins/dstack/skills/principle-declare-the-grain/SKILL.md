---
name: principle-declare-the-grain
description: "Apply when creating a table or joining two. State what one row is, and guard its key with a test."
user-invocable: false
---

# Declare the Grain

Before writing a table's logic, write one sentence that says what one row is, such as one order line per day. The primary key follows from that sentence. Put the key in a uniqueness test.

Check each join against both grains. A join that matches one row to many multiplies rows. Joining a coarser table (one row per order) to a finer one (one row per order line) repeats each coarse row once per match, so every sum of the coarse table's columns downstream is wrong. Do not fix a fan-out with `DISTINCT`. Fix the grain or the join key.

When the grain changes, it is a new table or a versioned change, not a quiet edit.

The test: if you join this table to another on its key, does the row count stay the same?
