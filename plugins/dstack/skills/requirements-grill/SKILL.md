---
name: requirements-grill
description: "Turn a data request into a spec before anything is built, by interviewing the requester in rounds about the decision it serves, grain, freshness, history, existing metrics, sensitive data, and the cost of a wrong number. Use when a request for a table, dashboard, extract, or pipeline leaves any of those unstated, or for /requirements-grill."
---

# Requirements grill

Call the Skill tool for `grilling` and run the interview by its rounds. This skill names the branches a data request has. The output is a spec in the conversation. This skill does not edit `GLOSSARY.md` or `METRICS.md`. When a metric name comes up, hand it to the **definition-grill** skill, which owns those files.

## Before the first round

Restate the request in one or two sentences: who asked, what they want to decide, and what they asked to receive. Then gather the facts a round would otherwise ask for. Read `GLOSSARY.md` and `METRICS.md`, find the existing tables and models the request touches, and run read-only queries for their grain, row counts, newest partition, and history depth. Dry-run warehouse queries first. Never ask the requester something a file or a query can answer.

## The design tree

Each branch below is a frontier question once its prerequisites are settled. Skip a branch only when a fact you found already settles it, and say which fact.

1. **Decision.** Who uses the result, for which decision, and how often. A number nobody acts on is a reason to stop.
2. **Delivery.** A table, a view, a dashboard, an extract, or an alert, and who else will read it. A reader outside the requester's team makes the schema a contract (the **contract-the-schema** principle skill).
3. **Grain.** What one row of the result is, and its key (the **declare-the-grain** principle skill).
4. **Metrics.** Each number the result shows. A name already in `METRICS.md` → confirm that definition is the one meant. A name missing from it, or meant differently → stop this branch and run the **definition-grill** skill for that metric. Its downstream questions wait for that session.
5. **Dimensions and filters.** How the result is sliced and what is left out, including test and internal records.
6. **Freshness.** How fresh the data must be by when, and how late data and corrections land (the **state-the-freshness** principle skill).
7. **History.** How far back the result must go, and whether past values are frozen or restated. History that the sources do not yet cover means a backfill, planned as its own operation (the **backfill-on-purpose** principle skill).
8. **Sources.** Which systems the data comes from, who owns each, and whether its grain supports the requested grain.
9. **Sensitive data.** Personal or confidential fields, who may see them, and whether the result must mask or aggregate them.
10. **Failure.** What happens if the number is wrong or late, who notices, and how fast. This sets how much testing and reconciliation the build needs.
11. **Cost.** How often the result is computed and how much it may scan (the **price-the-scan** principle skill).

## The spec

When the frontier is empty and the requester confirms the shared understanding, write the spec as one block, one line per branch, each line the settled answer:

```
Goal: <decision it serves, for whom>
Delivery: <artifact and readers>
Grain and key: <one row is ...; key ...>
Metrics: <name → METRICS.md section, or "pending definition-grill">
Dimensions and filters: <...>
Freshness: <deadline, late data handling>
History: <window; backfill needed or not>
Sources: <system, owner, grain>
Sensitive data: <fields and handling, or none>
If wrong or late: <impact, detection>
Cost: <schedule, scan budget>
Open: <anything the requester deferred, with who decides>
```

Hand the spec to the design step, which starts with **architect** for the table layout. Do not start building until the requester has confirmed the spec.
