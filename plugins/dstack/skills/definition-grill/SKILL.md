---
name: definition-grill
description: "Interview the user about what a business term or metric means, settle each conflict between definitions with rows from a real query, and record the result in GLOSSARY.md, METRICS.md, and docs/decisions/ as it is decided. Use before creating a metric, before another team starts using an existing one, when two reports disagree because they count differently, or for /definition-grill."
---

# Definition grill

Call the Skill tool twice, for `grilling` and then `data-modeling-docs`. Run the interview by the **grilling** skill's rounds, and keep the ledgers by the **data-modeling-docs** skill. The rules below add what a metric or term interview needs on top of those two.

## Before the first round

Gather the facts yourself. Do not ask the user for them.

1. Read `GLOSSARY-MAP.md`, `GLOSSARY.md`, and `METRICS.md` if they exist.
2. Find every place the term or metric is computed. Search models, views, scheduled queries, BI calculated fields, notebooks, and ad hoc SQL for the name, its `_Avoid_` synonyms, and the columns it sums.
3. For each implementation found, write down its grain, filters, time basis, and the expression it sums.
4. Two or more implementations, or an implementation that disagrees with the ledger → compare them per [compare-definitions.md](references/compare-definitions.md) before the first round.

Delegate the search and the comparison to subagents when they are large. Give a subagent that reads SQL or runs the comparison the `lineage and reconciliation` role from de-mode's Subagents section.

## Conflicting definitions

A conflict is settled by rows, never by preference. Lower both definitions to one shared key, run the comparison, and put the result in front of the user as the first question of the round:

```
Definition A (METRICS.md, finance_daily_revenue): 8100 across 7 orders.
Definition B (sales_daily_revenue): 10600 across 8 orders.

| difference      | rows | amount A | amount B | gap   | cause in the SQL                                  |
| only_in_a       | 1    | 600      | 0        | 600   | B drops cancelled orders, A keeps invoiced ones   |
| only_in_b       | 2    | 0        | 1100     | -1100 | A needs an invoice and drops test orders          |
| amount_differs  | 2    | 2500     | 4500     | -2000 | A subtracts refunds                               |
| period_differs  | 2    | 3200     | 3200     | 0     | A dates by invoice, B by order                    |
```

Attribute every class to the condition in the SQL that causes it, and prove the attribution with two or three sample rows of that class. A class you cannot attribute is an open fact, not a question for the user. Keep querying until it is explained.

Then ask the decisions that remain, each with your recommendation, in the **grilling** skill's format:

- Is this one metric with a wrong implementation, or two metrics that need two names? Two departments that count one word differently own two metrics.
- For each class of difference, does that case belong inside or outside the definition?
- Which model is the one implementation, and which role owns the definition?

## Writing the ledgers

When the user settles a term, update `GLOSSARY.md` at that moment. When they settle a metric, write or edit its `METRICS.md` section with every field filled. When one word turns out to be two metrics, give each its own name and section, cross-reference them under `_Avoid_`, and add the word to `GLOSSARY-MAP.md` when the two belong to different contexts.

Offer a decision record only when the choice meets all three conditions in the **data-modeling-docs** skill. Choosing a metric's time basis or grain often does.

## Boundaries

- Every query in this skill is read-only. Dry-run warehouse queries and read the bytes before running them. Use a development dataset or a sample window.
- Editing the ledgers is in scope. Changing the implementing model, a dashboard, or a definition another team already reads waits for the user, per de-mode's Autonomy section. Record the gap between the settled definition and the current model in your report, as the next task.
- The session ends when the **grilling** skill's frontier is empty and the user confirms the definitions. Report the ledger edits, the comparison table, and each model that no longer matches its definition.
