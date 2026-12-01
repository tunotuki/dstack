# Decision record format

Decision records live in `docs/decisions/` with sequential numbers: `0001-slug.md`, `0002-slug.md`. Create the directory when the first record is needed. To number a new record, find the highest existing number and add one.

## Template

```md
# {Short title of the decision}

{One to three sentences: the context, what was decided, and why.}
```

A record can be a single paragraph. Its value is that it says a decision was made and why. Do not fill out sections for their own sake.

## Optional sections

Add these only when they carry information a reader needs.

- **Considered options.** The rejected alternatives, when the rejection is not obvious.
- **Consequences.** Downstream effects a reader would not expect, such as a backfill that the decision forces or a reader that must migrate.

## When a decision changes

The models and their configuration say what the platform does, and they stay the source of truth for it. A record adds why. When the platform moves away from a record, write a new record for the new decision, list the old approach under Considered options with the reason it was dropped, and delete the old record. Git keeps it. Delete any record that fails the bar below.

## When to offer a record

All three must be true:

1. **Hard to reverse.** Changing it later costs a migration, a backfill, or a contract break.
2. **Surprising without context.** A reader looking at the models would wonder why it was done this way.
3. **The result of a real trade-off.** There were genuine alternatives and one was picked for stated reasons.

### What qualifies in data work

- **Grain.** "The orders mart has one row per order line, not per order, because refunds are issued per line."
- **Partitioning and clustering.** "Events are partitioned by event date, not load date, because every reader filters on event date."
- **Retention.** "Raw clickstream is kept 400 days to cover a year-over-year comparison."
- **Layering.** "Marts read only from the staging layer, never from raw tables."
- **Slowly changing dimensions.** "Customer segment is type 2, because finance restates past months by the segment at the time."
- **Contract strictness.** "Tables other teams read have enforced contracts. Internal tables do not."
- **Backfill method.** "History is rebuilt month by month into a staging table and swapped in, never written in place."
- **Constraints not visible in the models.** "Personal data stays in one region for a legal requirement."
- **Rejected alternatives when the rejection is not obvious.** If a streaming load was considered and a nightly batch won for a stated reason, record it.

Adding a column, renaming a model, or fixing a filter does not qualify.
