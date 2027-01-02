# dstack

> **dstack is dormant since 2027-01-02.** Data work continues in [de-stack](https://github.com/tunotuki/de-stack).

A skill stack for data engineers, for Claude Code. A fork of [pstack-claude](https://github.com/michael-denyer/pstack-claude) (Michael Denyer), which ports [pstack](https://github.com/backnotprop/pstack) by Lauren Tan (poteto). See the repository [NOTICE](https://github.com/tunotuki/dstack/blob/main/NOTICE.md) for provenance.

Tell `de-mode` your goal and it invokes the workflow that fits. It keeps code concise, simple, and verified, and it reports what it checked.

## What it contains

- Skills: Markdown instructions the agent reads. Public ones appear as `/dstack:<name>` slash commands.
- Agents: `dstack:de-agent`, `dstack:sql-reviewer`, and `dstack:comment-sicko`.
- A SessionStart hook that injects the de-mode routing mandate unless your `dstack-models.md` sheet turns it off.
- Local scripts for watching and shipping pull requests, orchestrating multi-phase plans, and auditing worktrees.

## Data handling

dstack has no server or telemetry. Anything its skills ask your agent to read, including session transcripts, goes to your model provider. Scripts run locally, and PR tools use your GitHub CLI login.

## Links

- [Repository](https://github.com/tunotuki/dstack)
- [Reference](https://github.com/tunotuki/dstack/blob/main/docs/reference.md)
