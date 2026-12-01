---
name: data-modeling-docs
description: "Build and sharpen a data project's shared language as you design. Business terms go in GLOSSARY.md, metric definitions in METRICS.md, and platform decisions in docs/decisions/. Use when a business term or a metric's meaning is under discussion, when writing or editing GLOSSARY.md or METRICS.md, or when recording a modeling, grain, retention, layering, or partitioning decision. Use for /data-modeling-docs."
---

# Data modeling docs

Build the project's shared language while you design, and write it down the moment it settles. This skill is the active discipline: challenge terms, test their boundaries against real rows, and record what was decided. Reading `GLOSSARY.md` or `METRICS.md` for vocabulary is a habit any skill can have. Use this skill when the language is changing.

## Three ledgers

| File | Holds | Never holds |
| --- | --- | --- |
| `GLOSSARY.md` | Business terms. What a **Customer**, an **Order**, or **Revenue** is, in the business's words. | Formulas, SQL, table names, filters. |
| `METRICS.md` | One section per metric. Grain, formula in business terms, inclusions and exclusions, time basis, and the one model that implements it. | Free-form notes, open questions, SQL text. |
| `docs/decisions/` | Platform decisions that are hard to reverse. Modeling approach, grain, retention, layering, partitioning, slowly changing dimension type, contract strictness, backfill method. | Routine changes such as an added column. |

A glossary term says what a thing is. A metric says how to count it. Keep the two apart. A metric's formula, grain, and implementing model are implementation details, and they do not belong in `GLOSSARY.md`. A metric's name and its words reuse glossary terms in bold.

Formats: [GLOSSARY-FORMAT.md](GLOSSARY-FORMAT.md), [METRICS-FORMAT.md](METRICS-FORMAT.md), [DECISION-FORMAT.md](DECISION-FORMAT.md).

## File structure

Most data projects have one context, with the ledgers at the repository root:

```
/
├── GLOSSARY.md
├── METRICS.md
├── docs/
│   └── decisions/
│       ├── 0001-daily-grain-for-orders-mart.md
│       └── 0002-partition-events-by-event-date.md
└── models/
```

A `GLOSSARY-MAP.md` at the root means the project has several contexts, usually one per department or domain. The same word often means different things across them. Sales may count an order when it is placed, and finance when it is invoiced. The map draws that boundary, says where each context's ledgers live, and names each term that two contexts share with different meanings:

```
/
├── GLOSSARY-MAP.md
├── docs/decisions/            ← platform-wide decisions
└── domains/
    ├── sales/
    │   ├── GLOSSARY.md
    │   ├── METRICS.md
    │   └── docs/decisions/
    └── finance/
        ├── GLOSSARY.md
        ├── METRICS.md
        └── docs/decisions/
```

Create files lazily. Write `GLOSSARY.md` when the first term is resolved, `METRICS.md` when the first metric is, and `docs/decisions/` when the first decision qualifies. When contexts exist, infer which one the topic belongs to. If you cannot tell, ask.

## During the session

### Challenge against the ledgers

When the user uses a term or a metric in a way that conflicts with `GLOSSARY.md` or `METRICS.md`, say so at once. "METRICS.md counts **Revenue** on the invoice date, but you are describing it on the order date. Which one do you mean?"

### Sharpen fuzzy language

When a word is vague or carries two meanings, propose one canonical term. "By customer, do you mean the account that signed the contract or the person who placed the order? They are two terms."

### Test the boundary with real rows

Stress a definition with the cases that move numbers: returns and refunds, cancellations after invoicing, split or partial invoices, corrections after a period closes, a currency converted on a different date, rows that land after the deadline, time zone boundaries at midnight, and test or internal records. Fetch a few real rows for each case with a read-only query and show them. Ask the user to place each row inside or outside the definition.

### Cross-reference with the code and the warehouse

When the user states how a number is computed, check the models. When you find two definitions of one name, read both, lower them to a shared grain, and run the comparison in the **definition-grill** skill's [comparison reference](../definition-grill/references/compare-definitions.md). Report which condition moves how many rows and how much. Finding these facts is your job. Do not ask the user for anything a query or a file can tell you.

### Update the ledgers inline

When a term or a metric is resolved, update the file at that moment. Do not batch the edits. A metric that changes in `METRICS.md` names its implementing model. If the model does not match the new definition yet, record that in the session, not in the ledger.

Queries in this skill are read-only. Dry-run a warehouse query and read the bytes it will scan before you run it. Run against a development dataset or a sample window. Writing a production table, or changing a metric definition another team reads, waits for the user per de-mode's Autonomy section.

### Offer decision records sparingly

Offer a decision record only when all three are true:

1. **Hard to reverse.** Changing your mind later costs a migration, a backfill, or a contract break.
2. **Surprising without context.** A future reader will wonder why it was done this way.
3. **The result of a real trade-off.** There were genuine alternatives and one was picked for stated reasons.

If any one is missing, skip the record. Grain, partition key, retention, layering, slowly changing dimension type, contract strictness, and backfill method often qualify. Adding a column does not.
