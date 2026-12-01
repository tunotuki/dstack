# CHANGES

This file is the release changelog, with one `## <version> - <title>` entry per release, newest first. The history of the upstream project, up to pstack-claude 0.9.162, is kept in [`docs/UPSTREAM-CHANGES.md`](docs/UPSTREAM-CHANGES.md).

## 0.3.0 - Data engineering principles

- Added nine principle leaves for data engineering, indexed in a new Data group of `de-mode`'s Principles section: Declare the Grain, Define Once, Contract the Schema, Expand Then Contract, Rerun Safely, Backfill on Purpose, Price the Scan, Reconcile the Count, and State the Freshness. Each names when it applies and ends with a self-check.
- Removed `principle-experience-first`. Product and UX tradeoffs are outside dstack's scope.
- The package now has 76 skill directories: 44 public skills and 32 principle leaves.

## 0.2.0 - de-mode router for data engineering

- Renamed the router skill `poteto-mode` to `de-mode` and its delegate agent `poteto-agent` to `de-agent` (`dstack:de-mode`, `dstack:de-agent`). Every reference, the generator, and the tests follow the new names.
- The SessionStart routing instruction now sends a task to `de-mode` when it touches more than one model, table, or pipeline file, changes a table's schema, grain, keys, or partitioning, adds or changes a metric definition, or chases a wrong, late, slow, or expensive number whose cause is unknown.
- `de-mode` gains data-engineering non-negotiables (grain and key first, metric definitions before SQL, dry run before a scan, reconciled numbers as the done signal) and an Autonomy section that pauses on production writes, `DROP`, `TRUNCATE`, `DELETE`, partition overwrites, the real run of a backfill, IAM and `terraform apply`, dashboard publishing, and shared metric definition changes.
- `models.json` adds the `definition rulings` (default tier) and `lineage and reconciliation` (worker tier) roles, and the default panel drops `haiku`, so every default runs on Sonnet or above. `setup-dstack` writes the new rows.
- The SessionStart hook now injects on Windows without Git Bash. Claude Code runs a hook there in PowerShell, which failed to parse the old command. The `hooks.json` command is now read by both shells: Bash runs `session-start.sh`, and PowerShell skips the shell lines as a block comment and runs `session-start.ps1`. `tools/generate.mjs` checks the executable bit of every script that opens a line of the command.

## 0.1.0 - Fork of pstack-claude, Claude Code only

dstack starts from [michael-denyer/pstack-claude](https://github.com/michael-denyer/pstack-claude) at `abedb40` (0.9.162), a Claude Code port of [pstack](https://github.com/backnotprop/pstack) by Lauren Tan (poteto).

- Removed every build for a runtime other than Claude Code (Codex, Pi, OMP, OpenCode, Grok, Antigravity, Muse, GitHub Copilot, MiniMax, Kimi, DeepSeek Harness), their hooks, the installer, the Pi scheduler models, the upstream sync tooling, and their tests.
- Renamed the plugin, the marketplace, the plugin directory, and the namespace from `pstack` to `dstack`: skills and agents are now `dstack:<name>`, the override sheet is `dstack-models.md`, and the opt-out variable is `DSTACK_SESSION_HOOK`.
- `session-start.sh` and `session-start.ps1` now serve Claude Code only.
- Reduced CI to the generated-files check, the skill checks, and the Windows hook job.
- Added `NOTICE.md` provenance for the fork, pinned to upstream commits.

The skill content is unchanged from upstream apart from the rename; data-engineering skills arrive in later releases.
