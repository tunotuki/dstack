---
name: setup-dstack
description: Configure which models dstack uses per role. Detects available models and writes the override sheet. Use for /setup-dstack, "configure dstack models", changing dstack's model choices, changing how often dstack asks (the approval mode), or turning the SessionStart hook on or off.
---

# Setup dstack

Write the per-role model override sheet. Each dstack skill names a default model inline; the override sheet adapts those defaults to the models you actually have access to.

On Claude Code the config directory is `$CLAUDE_CONFIG_DIR` when that variable is set and `~/.claude` otherwise. This skill calls it `<config>`, and the user sheet is `<config>/dstack-models.md`. A project sheet, `.claude/dstack-models.md` at the repository root (`git rev-parse --show-toplevel`; outside a repository, the directory Claude Code starts in), is committed with the repository and replaces the user sheet in that project. The session hook reads it whenever it exists. The model rows defer to it through the line step 6 writes under its heading, so a hand-written project sheet needs that line too. Claude Code has no auto-applied "rules" mechanism like Cursor's `.mdc`, so inclusion is explicit: the user adds a line to `<config>/CLAUDE.md` such as:

```text
@<config>/dstack-models.md
```

with `<config>` written as the resolved path, so the file is loaded as context for every session. A project sheet loads from `@.claude/dstack-models.md` in the `CLAUDE.md` at the repository root.

## Steps

### 1. Detect available models

Enumerate the model names the `Agent` tool's `model` parameter accepts in this session. That is the dependable source. On Claude Code they are the family names listed in [Models](#models) below, each running that family's current model, and a full model ID is rejected. The default panel is listed there too. The panel is chosen for cross-family diversity. Ask the user to confirm or paste any additional slugs they want available. Never write a real slug you have not confirmed is available. The aliases `inherit-parent` and `auto` are always valid even though they are not detected slugs. Both mean the role runs on the parent session's model, which the `Agent` call expresses by omitting `model`.

### 2. Load current state

First ask whether to configure the user sheet, for every project, or the project sheet, for this repository on any machine. The rest of the steps use the chosen sheet.

The default role-to-model mapping is the rule shape shown in the Write the override sheet step below. If the chosen sheet already exists, read it and treat its values as the current choices. Otherwise start from those defaults. A line whose role is not in that shape, such as `how critics`, `architect runners`, `reflect tooling`, or `why investigators`, is from a retired role. Drop it. An older sheet may name full model IDs that start with `claude-`, which the `Agent` tool rejects. Replace each with its family name, the word after `claude-`.

### 3. Map and confirm

Show every role with its current model, marking any real slug not in the detected set as needing a choice. Also list each line step 2 dropped or rewrote. Ask whether to accept as-is or change specific roles, offering the detected models plus `inherit-parent` and `auto` as the options. Prefer `AskUserQuestion` over free text. For panel roles (arena runners, interrogate reviewers) the value is a list, and one subagent runs per entry, alias entries included, so the list length sets the count. `arena cross-judge pool` is also a list, but Arena runs one judge. It tries only values from a family other than the parent's, in list order, so order it by preference. An `inherit-parent` or `auto` value never judges. `swarm workers` is the default model for every worker unless a race or comparison assigns another model per arm.

Then ask for the default reasoning effort, the `default effort` line. It is `session`, which keeps the parent session's effort, or one of the levels in [Models](#models). Start from the default listed there. Every role value without a suffix runs at it. Then ask whether any role should run at another level. A role value may carry one after its slug, as in `<slug> @xhigh`; panel entries take their own, as in `<slug> @xhigh, <slug> @max`. Each level is passed as the dispatch's effort, so the choice holds without changing the session. Leave the suffix off for the default effort.

### 4. Choose whether the session hook routes tasks, and how often dstack asks

The plugin's `SessionStart` hook injects the de-mode mandate on startup, resume, clear, and compact. Ask whether to keep the hook. The default is on. The answer is the `session hook` line in the sheet: `on` or `off`. With no sheet or no line, the hook injects. An environment that sets `DSTACK_SESSION_HOOK=off` keeps the hook off whatever the sheet says. A Claude Code cloud session (`CLAUDE_CODE_REMOTE=true`) starts with an empty home, so a user sheet written there does not reach the next session. To keep the hook off there, tell the user to set `DSTACK_SESSION_HOOK=off` in the cloud environment's settings or to commit a project sheet.

Then ask how often dstack asks before it acts, the `approval mode` line. Offer `judgment-only` (the default: ask only at a stop point and where only a human can decide) and `confirm-each` (also ask before each skill, each playbook step, and each Guided path gate). Recommend `judgment-only` and say that both keep every stop point. `DSTACK_APPROVAL_MODE` in the environment takes the place of the sheet's line, and the user's own words in a session take the place of both. With no line the default is `judgment-only`, and any value other than the two names counts as `confirm-each`. The table of what each mode asks is in [approval-modes.md](../de-mode/references/approval-modes.md). The hook reads the line only while it is on; with the hook off, de-mode reads it itself.

### 5. Validate

Every real slug written must be in the detected set. `inherit-parent` and `auto` always pass. Validate the slug without any `@<level>` suffix, and the level against the effort levels in [Models](#models). The `default effort` value is one of those levels or `session`. If a chosen real slug or level is not available, stop and ask again.

### 6. Write the override sheet

Write the sheet with the shape below. Overwrite the whole file so re-runs stay idempotent. A project sheet also gets this line under its heading, so a session that loads both sheets knows which one counts: `This project's sheet. In this repository it replaces the user's dstack-models.md; ignore that sheet's lines.`

```markdown
# dstack model configuration

Per-role model overrides for dstack skills. Each dstack SKILL.md names its defaults in a Models section; the values here override those defaults. Delete a line to fall back to the skill default. A value of `inherit-parent` or `auto` runs that role on the parent session's model (the `Agent` call omits `model`); an alias entry in a panel list still counts toward that panel's fan-out. A model may carry a reasoning effort, as in `opus @xhigh` (levels: low, medium, high, xhigh, max); the role's subagent then runs at that level, each entry of a panel list on its own. `default effort` sets the level for a value without one; `session` starts from the parent session's effort. `session hook: off` stops dstack's routing hook from injecting the de-mode mandate; any other value, or no line, leaves it on. Setting `DSTACK_SESSION_HOOK=off` in the environment also keeps the hook off. `approval mode: judgment-only` (the default) asks only at a stop point and where only a human can decide; `approval mode: confirm-each` also asks before each skill, each playbook step, and each Guided path gate. Any other value counts as `confirm-each`, and `DSTACK_APPROVAL_MODE` in the environment takes its place.

feature, refactoring: sonnet
bug-fix: opus
perf-issue: opus
hillclimb: opus
judgment and prose: opus
definition rulings: opus
lineage and reconciliation: sonnet
strongest judgment: fable
arena runners: opus, fable, sonnet
arena cross-judge pool: opus, fable, sonnet
swarm workers: opus
interrogate reviewers: opus, fable, sonnet
thermos reviewers: opus
no-comments reviewer: opus

default effort: session
session hook: on
approval mode: judgment-only
```

### 7. Wire it in

On Claude Code, if `<config>/CLAUDE.md` does not already include `<config>/dstack-models.md`, append an `@` line naming the sheet's resolved path, such as `@~/.claude/dstack-models.md`, so the model rows load on every session. For a project sheet, append `@.claude/dstack-models.md` to the `CLAUDE.md` at the repository root instead, if it is not there, and tell the user to commit both files.

### 8. Confirm

Tell the user where the override was written, how its model rows load, and whether the plugin hook is on, and which approval mode it sets. When `DSTACK_SESSION_HOOK` is `off` in the environment, say that it keeps the hook off over the sheet. Re-running this skill updates the override sheet.

### 9. Offer a verification skill (optional)

Check whether the project has a way to drive the real app for proof (a project `verify` or `verify-*` skill, or an existing harness). If not, offer once: "want a project-local verification skill, so agents can drive the app the way a user does and prove changes work? I can generate one with /create-verification-skill." On yes, invoke [`/create-verification-skill`](../create-verification-skill/SKILL.md). On no, move on without pushing.

### 10. Offer a formal verification skill (optional)

Check whether the project already has a formal verification skill (a project skill that runs a model checker, a proof, or another verifier against the code). If not, offer once: "want a formal verification skill, so agents can prove a key property of your code holds in every case in scope, not only the cases tests reach? I can generate one with /create-formal-verification-skill." On yes, invoke [`/create-formal-verification-skill`](../create-formal-verification-skill/SKILL.md). On no, move on without pushing.

## Models

Stamped from `plugins/dstack/models.json` (edit there, rerun `tools/generate.mjs`).

- Available Claude models: `opus`, `fable`, `sonnet`, `haiku`
- Default panel: `opus`, `fable`, `sonnet`
- Reasoning effort levels: `low`, `medium`, `high`, `xhigh`, `max`
- Default reasoning effort: `session`
- Single-role default: `opus`
