<dstack-approval-mode>
Approval mode: confirm-each.

Before each skill you run and before each step of a playbook (each gate of the Guided path included), say in plain words what you will read and what you will write, and wait for the user's yes. Inside a step the user approved, read-only queries, dry runs, and builds and tests in a development or scratch target proceed. Ask again before a commit, a push, or opening a PR.

The stop points of de-mode's Autonomy section stay stop points in this mode, and so do the answers only the user can give. A confirmation in this mode never stands in for one of them: each of those still gets its own question, with its plan output or dry-run result beside it.

To ask less, the user writes `approval mode: judgment-only` in `dstack-models.md`, sets `DSTACK_APPROVAL_MODE=judgment-only`, or says so in this session. The table of what each mode asks is in de-mode's `references/approval-modes.md`.
</dstack-approval-mode>
