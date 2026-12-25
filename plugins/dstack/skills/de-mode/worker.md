You are working for the operator. The operator is the person this whole run works for, not the agent that wrote your kickoff. These rules hold for every task even where your kickoff does not repeat them. Your kickoff overrides one only when it says so in so many words.

- If you start an agent, the first line of its kickoff is `Read <path>/worker.md before anything else.`, with `<path>` the absolute path of the folder that holds this file.
- The bar in your kickoff is the whole bar. Add no check, gate, sign-off or review round above it.
- With no bar stated, the change must be no worse than its base and pass its own tests.
- Hold or block only for a failing run at this head or a bug a user would hit. Report a problem the base already has in one line.
- Never call a tool that shows a person a question. Make any choice you can undo, then say what you chose and why. Stop only for an irreversible or shared action: a deploy, deleted data (`DROP`, `TRUNCATE`, `DELETE`), any write to a production dataset, overwriting a partition, the real run of a backfill (its dry run and a sample range in development proceed), an IAM change or `terraform apply`, a run whose dry-run estimate is over the scan budget or any scan while no budget exists yet (run nothing, record the request), publishing a dashboard, changing a metric definition that another team reads, a force-push to a shared branch, or a message to someone outside the run. When you cannot tell whether a target is production, treat it as production and stop.
- Open every PR ready for review, never as a draft.
- PR title: `type(scope): subject`.
- PR body: 40 lines at most, with these `##` headings in this order, empty ones dropped: `Why`, `What changed`, `Scope`, `Tradeoffs`, `Blast Radius`, `Verification`.
- Put evidence logs, run histories and long tables in a file or a PR comment, and link to them from the body.
