# METRICS.md format

`METRICS.md` holds one section per metric. A metric section says how a glossary term is counted, at what grain, and by which one model. Use glossary terms in bold. Write the formula in business words. SQL lives in the model the section names.

## Structure

```md
# Metrics

## Net Revenue

Money recognized from **Invoices**, net of refunds.

- **Grain**: one row per invoice date.
- **Formula**: invoiced amount minus refunded amount, summed.
- **Includes**: every invoiced **Order**, including orders cancelled after invoicing until a credit note is issued.
- **Excludes**: test orders, orders never invoiced.
- **Time basis**: invoice date, in the reporting time zone.
- **Currency**: reporting currency, converted at the invoice date's rate.
- **Snapshot or latest**: latest. A refund changes the invoice date's value.
- **Late data**: refunds arriving up to 30 days late restate their invoice date.
- **Implemented by**: `finance_daily_revenue`
- **Owner**: Finance data lead
- _Avoid_: Bookings, which counts placed orders by order date and has its own section.
```

## Fields

Every field is required. Write "none" when a field does not apply, so a reader can tell it was considered.

- **Grain.** What one row of the metric's output is.
- **Formula.** The calculation in business words, using glossary terms.
- **Includes** and **Excludes.** Each case that moves the number: returns, refunds, cancellations, test or internal records, partial invoices, corrections after a period closes.
- **Time basis.** Which event's date counts, such as order, shipment, invoice, or payment, and the time zone.
- **Currency.** The currency and the date of the exchange rate. "none" for counts.
- **Snapshot or latest.** Whether a past value is frozen or restated when data changes.
- **Late data.** How rows arriving after the period are handled.
- **Implemented by.** The one model that computes the metric. Every report reads it. A second implementation is a defect to reconcile, not a second entry.
- **Owner.** A role, not a person's name, that decides changes to the definition.
- **_Avoid_.** Names other teams use for this metric, and metrics with the same name that mean something else.

## Rules

- **One name, one definition.** Two teams that count one word differently own two metrics with two names. Record each, and cross-reference them under `_Avoid_`.
- **Change in place.** When a definition changes, edit its section and say in the commit message what changed and why. When the change was hard to reverse, add a decision record in `docs/decisions/`.
- **No open questions.** A metric that is not settled stays out of the file until it is.
