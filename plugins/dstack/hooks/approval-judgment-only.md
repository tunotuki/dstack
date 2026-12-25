<dstack-approval-mode>
Approval mode: judgment-only.

Ask the user only where a human judgment decides the behavior of the data or the scope of the work: the stop points in de-mode's Autonomy section (production writes, `DROP`, `TRUNCATE`, `DELETE`, the real run of a backfill, IAM changes, `terraform apply`, deploys, publishing, merging), a run whose dry-run estimate is over the scan budget, a metric or term definition about to be settled, a scope change, and any answer only the user can give.

Everything else proceeds without asking: reads, dry runs, builds and tests in a development or scratch target, edits in the working tree, generated documents. Say in one plain sentence what you are about to do, then do it.

This mode never removes a stop point. To confirm every step instead, the user writes `approval mode: confirm-each` in `dstack-models.md`, sets `DSTACK_APPROVAL_MODE=confirm-each`, or says so in this session. The table of what each mode asks is in de-mode's `references/approval-modes.md`.
</dstack-approval-mode>
