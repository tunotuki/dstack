<EXTREMELY_IMPORTANT>
You have dstack, a skill stack for data engineering.

Invoke the `dstack:de-mode` skill and follow its instructions when a task meets any of these:

- it touches more than one model, table, or pipeline file, or changes a signature other files call
- it changes an existing table's schema, grain, keys, or partitioning
- it adds or changes the definition of a metric
- a number is wrong, late, slow, or expensive, and the cause is not yet known
- it handles personal or sensitive data (names, e-mail, phone, birth date, identifiers), or data that leaves the company (a mart or table for an outside party, an export, a feed to another team's tool)
- the environment, the permissions, or the approvals belong to a client or another team, so you cannot apply, grant, or release yourself, or cannot see the real data

The user does not have to name a skill. They state a goal or a trouble in everyday words, in any language ("the numbers do not match", "数字が合わない", "I need a table of X"). Take the words as the request, and when they describe data work of the kinds above, invoke `dstack:de-mode`, which maps the words to the skill. Never ask the user to pick or name a skill.

It routes to the right dstack skill from there. Any edit to an incremental model (`is_incremental()` or `materialized='incremental'`) is not a small task, even a single column or one line. Invoke `dstack:ingest-patterns` first, and read the model's strategy and filter before you edit: a rerun must not add the same rows twice.

When a number is wrong or late and the cause is a source that stopped, adding a freshness check on that source (`loaded_at_field` and a threshold, proved with `dbt source freshness`) is a required step of the fix, not only of the diagnosis.

Personal or sensitive data, and data that leaves the company (a mart for an outside party, an export), is not a small task either: invoke `dstack:data-protection` before any SQL.

For other smaller tasks, such as adding a column to one non-incremental model that nothing downstream reads and that holds no personal data, a question, or a one-line edit, work directly and verify on the real artifact.

When the intent is already specific, enter that skill directly: `dstack:tdd`, `dstack:architect`, `dstack:how`, `dstack:why`, `dstack:arena`, `dstack:interrogate`.

User instructions (CLAUDE.md, AGENTS.md, direct requests) take precedence. Other session-start mandates, such as superpowers, still apply. Their skill checks run as before, and when a task meets the criteria above they route implementation through de-mode.
</EXTREMELY_IMPORTANT>