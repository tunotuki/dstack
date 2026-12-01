# GLOSSARY.md format

## Structure

```md
# {Context name}

{One or two sentences on what this context is and why it exists.}

## Language

**Order**:
A request from a **Customer** to buy one or more products, counted once it is placed.
_Avoid_: Purchase, transaction, booking

**Invoice**:
A request for payment for an **Order**, issued to its **Customer** when the order ships.
_Avoid_: Bill, charge

**Revenue**:
The money the business recognizes from **Invoices**, net of refunds.
_Avoid_: Sales, turnover, bookings
```

## Rules

- **Be opinionated.** When several words name one concept, pick one and list the others under `_Avoid_`.
- **Keep definitions tight.** One or two sentences. Say what the thing is, not how it is computed. The formula of a metric goes in `METRICS.md`.
- **Bold other glossary terms inside a definition.** Write `**Order**`, and let the sentence say how the two relate.
- **Business terms only.** A table name, a column, a layer name such as staging, or a general data term such as partition does not belong. Before adding a term, ask whether a person in the business would use it. Only those belong.
- **Group terms under subheadings** when clusters appear, such as Sales, Billing, and Fulfillment. A flat list is fine when they do not.

## Single and multiple contexts

**Single context.** One `GLOSSARY.md` at the repository root.

**Multiple contexts.** A `GLOSSARY-MAP.md` at the root lists each context, where its ledgers live, and the terms two contexts use with different meanings:

```md
# Glossary map

## Contexts

- Sales, in `domains/sales/`: orders and the pipeline, counted when an order is placed
- Finance, in `domains/finance/`: invoices, refunds, and recognized money

## Shared words with different meanings

- **Revenue**: Sales means the value of placed orders, which Finance calls **Bookings**. Finance means invoiced money net of refunds. Each context's METRICS.md names its own metric.
```

Infer the structure from the files:

- If `GLOSSARY-MAP.md` exists, read it to find the contexts.
- If only a root `GLOSSARY.md` exists, there is one context.
- If neither exists, create a root `GLOSSARY.md` when the first term is resolved.
