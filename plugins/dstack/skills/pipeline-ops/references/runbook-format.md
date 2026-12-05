# Runbook format

One `RUNBOOK.md` per pipeline, beside its code. The production watch prints `runbook=RUNBOOK.md#<alert>` on every alert, so each alert's section heading is the alert's name, letter for letter. [example/ops-shop/RUNBOOK.md](example/ops-shop/RUNBOOK.md) is a filled one.

## Sections

1. **The pipeline.** A table: owner (a team address), the page route and the ticket route, each source with its owner and its load column, the models, the readers and when they read, the schedule of every step (loader, freshness gate, build, watch), and each step's retries and timeout.
2. **The freshness promise.** The form from the skill's section 2, filled in.
3. **Alerts.** One `### <alert>` section per alert in `watch.yml`, plus `watch-broken`. Each section has these paragraphs, in this order, each starting with its bold label:

| label | holds |
| --- | --- |
| **Severity.** | page or ticket, the check's name, and what it measured, in one sentence |
| **What it means.** | what is wrong for a reader, and which other checks still pass, so nobody is reassured by them |
| **First step.** | one read-only query or command, in a code block, and how to run it. Its answer chooses the branch in **Then.** |
| **Then.** | one branch per answer of the first step: who acts and what they do. A rerun only when the step is rerun-safe |
| **Do not.** | the tempting action that clears the alert without fixing the cause |
| **Resolved when.** | the check that passes, and who is told |

## Rules

- A first step only reads. Anything that writes belongs in **Then.**, where a person decides.
- Write a first step as the person on call will run it, with the target named (`--target prod`), and run it once against production before handover.
- Name people by role or route, never by a person's name, and never write a credential, a host name that is secret, or a customer's data into the runbook.
- When an alert fires and the runbook did not help, fix the runbook in the same week: the next reader is the one who will need it.
