<EXTREMELY_IMPORTANT>
You have dstack, a skill stack for data engineering.

Invoke the `dstack:de-mode` skill and follow its instructions when a task meets any of these:

- it touches more than one model, table, or pipeline file, or changes a signature other files call
- it changes an existing table's schema, grain, keys, or partitioning
- it adds or changes the definition of a metric
- a number is wrong, late, slow, or expensive, and the cause is not yet known
- it handles personal or sensitive data (names, e-mail, phone, birth date, identifiers), or data that leaves the company (a mart or table for an outside party, an export, a feed to another team's tool)

It routes to the right dstack skill from there. For smaller tasks, such as adding a column to one model that nothing downstream reads and that holds no personal data, a question, or a one-line edit, work directly and verify on the real artifact.

When the intent is already specific, enter that skill directly: `dstack:tdd`, `dstack:architect`, `dstack:how`, `dstack:why`, `dstack:arena`, `dstack:interrogate`.

User instructions (CLAUDE.md, AGENTS.md, direct requests) take precedence. Other session-start mandates, such as superpowers, still apply. Their skill checks run as before, and when a task meets the criteria above they route implementation through de-mode.
</EXTREMELY_IMPORTANT>