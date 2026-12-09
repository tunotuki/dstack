# Requirements document: <title>

Version: 1 (update on every approved change; the Approvals table names the version it approves)
Status: draft | approved | superseded
Requester: <name or role, the person whose decision the result serves>
Data owner(s): <name or role per source>

## Purpose

<The one decision this serves, who makes it, how often.>

## Scope

<The artifacts the requester receives, each with its grain and key, its readers, and its sources.>

- <artifact: what one row is; key; readers; sources; dimensions and filters>

## Out of scope

<What a reader might expect and will not get. Each item has a reason.>

- <item: reason>

## Metrics and terms

| name | defined in | note |
| --- | --- | --- |
| <metric> | `METRICS.md` section "<name>" or `pending definition-grill, settled by <who>` | |

## Freshness and cost promise

- Freshness: <deadline per period; how late data and corrections land; who is told on a miss>
- History: <window; frozen or restated; backfill needed or not>
- Cost: <schedule; scan budget per run>
- If wrong or late: <impact; how it is noticed>

## Sensitive data

<Fields and their handling, or `none` and the sources read.>

## Acceptance criteria

| id | criterion | check (query or inspection) | expected | run by |
| --- | --- | --- | --- | --- |
| AC1 | <statement that can fail> | <query or steps> | <rows or totals, from the requirement> | <who> |

## Assumptions and open items

| item | owner | settle by |
| --- | --- | --- |
| <item> | <who> | <date> |

## Approvals

| gate | approver (role) | date | version approved | evidence (link or verbatim reply) |
| --- | --- | --- | --- | --- |
| A1 Requirements | | | | |
| A2 Design | | | | |
| A3 Acceptance | | | | |
