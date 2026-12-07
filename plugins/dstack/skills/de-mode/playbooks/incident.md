### Incident

**You own the first diverging layer. Plan, measure, hand over.** A number that disagrees with another, a table that is late, a failed run, or missing rows, cause unknown. Nobody changes SQL until a measurement names the layer where the data first goes wrong. This is Bug fix for data.

1. Restate the symptom as numbers with **incident-triage** section 1: the wrong number and where the reader saw it, the number they expected and its source, and the slice. Reproduce the wrong number with a query against the table the reader's tool reads, with the reader's filters. A gap between your number and theirs is the first finding.
2. Name the kind of incident (**incident-triage** section 2) and take its first measurement: the quantity at every layer, the newest period per layer, the first failing node in the run, or the row count at one grain.
3. If bad data is still being written, say so first and ask the user to pause the writers. Pausing a schedule is a production change. The time-travel window that restores a table is 7 days by default, so write down when the bad write started (**data-delivery** section 7).
4. List the path the number travels and measure it at every layer with `layer-bisect.sql` from **incident-triage**. Give a subagent on the `lineage and reconciliation` model the layers to measure when the path is long. The row with `first_divergence` set is the boundary.
5. At that boundary, lower both sides to one key and one amount and compare them. Name the class of each moved row and confirm the mechanism by reading the SQL at the line that does it. A divergence the layer is supposed to cause is not the incident.
6. Name the cause and hand it over by the table in **incident-triage** section 5. A transform goes to **test-first-data**, which writes the check that fails on the rows you named, then the fix in that layer. A definition goes to **Metric change**. A source that already differs goes to the load's owner. Never fix it in the layer where it surfaced.
7. Repair the history after the fix through **Backfill**. A table that must be restored first follows **data-delivery** section 7, and the restore waits for the user.
8. Close the gap that let it through (**principle-encode-lessons-in-structure**). Add the check that would have caught it to the watch (**quality-watch** section 8), and add or fix the runbook's first step for that alert (**pipeline-ops** section 5).
9. Write the account with **technical-writing** and **unslop**: the timeline, the numbers, the cause, the fix, and the check added. When the repair changes code or SQL, run **Opening a PR** for it, with the account linked.

Patterns this playbook covers by name, from [`book-pattern-map.md`](../references/book-pattern-map.md): Flow Interruption Detector (notice that data stopped arriving), Lag Detector (measure how far the target is behind), Late Data Detector (recognize a row that arrived after its period closed), Filter Interceptor (count what a filter removes so silent loss shows).

**Reply:** the symptom as two numbers with sources, the layer path with each measurement, the first diverging boundary, the rows that moved and the mechanism, the cause and who owns it, the layers you could not measure, and what waits for the user.
