# Metrics

## Net Revenue

Money recognized from **Invoices**, net of refunds.

- **Grain**: one row per invoice date.
- **Formula**: invoiced amount minus refunded amount, summed.
- **Includes**: every invoiced **Order**, including orders cancelled after invoicing until a credit note is issued.
- **Excludes**: test orders, orders never invoiced.
- **Time basis**: invoice date, in the shop's time zone.
- **Currency**: none. The fixture uses one currency in integer units.
- **Snapshot or latest**: latest. A refund changes the invoice date's value.
- **Late data**: none.
- **Implemented by**: `finance_daily_revenue`
- **Owner**: Finance data lead
- _Avoid_: Sales, bookings
