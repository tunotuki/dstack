# CHANGES

This file is the release changelog, with one `## <version> - <title>` entry per release, newest first. The history of the upstream project, up to pstack-claude 0.9.162, is kept in [`docs/UPSTREAM-CHANGES.md`](docs/UPSTREAM-CHANGES.md).

## 0.1.0 - Fork of pstack-claude, Claude Code only

dstack starts from [michael-denyer/pstack-claude](https://github.com/michael-denyer/pstack-claude) at `abedb40` (0.9.162), a Claude Code port of [pstack](https://github.com/backnotprop/pstack) by Lauren Tan (poteto).

- Removed every build for a runtime other than Claude Code (Codex, Pi, OMP, OpenCode, Grok, Antigravity, Muse, GitHub Copilot, MiniMax, Kimi, DeepSeek Harness), their hooks, the installer, the Pi scheduler models, the upstream sync tooling, and their tests.
- Renamed the plugin, the marketplace, the plugin directory, and the namespace from `pstack` to `dstack`: skills and agents are now `dstack:<name>`, the override sheet is `dstack-models.md`, and the opt-out variable is `DSTACK_SESSION_HOOK`.
- `session-start.sh` and `session-start.ps1` now serve Claude Code only.
- Reduced CI to the generated-files check, the skill checks, and the Windows hook job.
- Added `NOTICE.md` provenance for the fork, pinned to upstream commits.

The skill content is unchanged from upstream apart from the rename; data-engineering skills arrive in later releases.
