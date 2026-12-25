# dstack reference

Start with the [README](../README.md) for installation and your first task. The command table below is the upstream pstack-claude 0.9.162 skill set; dstack replaces and adds skills in later releases.

## Slash commands

The package includes 96 skill directories: 64 public skills and 32 `principle-*` references. Claude Code uses `/dstack:<name>`.

Find each skill's instructions in the [skills tree](../plugins/dstack/skills/).

| command | use it when |
| --- | --- |
| `/de-mode` | default entry point for any non-trivial task |
| `/how` | walk through how a subsystem works |
| `/why` | investigate why something was built this way (parallel multi-MCP evidence) |
| `/architect` | settle types and module shape before writing code that crosses a function boundary |
| `/arena` | run N parallel attempts at the same task and pick the best parts |
| `/interrogate` | have three different models try to break a diff |
| `/automate-me` | draft your own personal -mode skill from recent transcripts |
| `/reflect` | capture a long task's lessons as a skill edit |
| `/correct` | find the mistakes agents keep repeating in a repo and make each one impossible, enforced at the highest level that works |
| `/tdd` | fix a bug by writing the failing test first, then the fix |
| `/benchmark-checklist` | vet a measured speedup or regression (limiter, tuning, errors, repeat runs, end-to-end relevance) before you report or act on it |
| `/typescript-best-practices` | ground type-system discipline in TypeScript syntax |
| `/teach` | explain a subsystem plainly by composing how + why |
| `/swarm` | fan out N parallel workers across slices or races, then return one aggregated report |
| `/technical-writing` | write docs, RFCs, readmes, PR descriptions, and commit messages to one layered standard |
| `/bro` | restate the last message in plain human language, no jargon |
| `/requirements-grill` | turn a data request into a spec by interviewing for decision, grain, freshness, history, sensitive data, and failure impact |
| `/requirements-agreement` | turn a confirmed spec into a requirements document the requester approves, record the approval at each gate, and price every scope change in a change request before any work starts |
| `/definition-grill` | settle what a business term or metric means, compare conflicting definitions row by row, and record the result in GLOSSARY.md and METRICS.md |
| `/data-modeling-docs` | keep GLOSSARY.md, METRICS.md, and docs/decisions/ current while the data model is discussed |
| `/grilling` | stress-test a plan or decision with rounds of numbered questions, each with a recommended answer |
| `/test-first-data` | write the failing dbt unit test, data test, or contract before changing a model, see it fail for the predicted reason, then fix |
| `/schema-diff` | compare a table's columns before and after a change and say which differences break readers, writers, or cost |
| `/lineage-impact` | find every reader a data change reaches, including those outside dbt, and prove the safety fact with a before/after query |
| `/cost-check` | dry-run the bytes before a scan, gate it on the budget, and explain the gap from the actual bytes after |
| `/quality-watch` | generate a project `verify-<pipeline>` skill that builds the pipeline into scratch and proves its tables with grain, null-rate, reconciliation, and freshness checks, and a read-only production watch |
| `/sql-unslop` | clean up SQL by numbered rules and prove the rewrite returns the same rows |
| `/pipeline-ops` | prepare a pipeline for production: owner, freshness SLO, a read-only watch with severities and routes, a runbook per alert, retries and timeouts by failure class, and scheduled cost guards |
| `/data-consumption` | connect a pipeline to its readers: serve each metric from its one implementation, hand BI and extracts a stable surface, agree freshness, quality, and change notice in a consumer contract, and review usage to retire unread tables |
| `/deliverable-docs` | write the basic design (基本設計書), the detailed design (詳細設計書), and the delivery checklist (納品チェックリスト) a contracted pipeline is handed over with, each section filled from the project's real artifacts, with non-functional figures marked agreed, measured, or assumed, and open items and hand-off notes written down |
| `/data-delivery` | set up dev, ci, and prod targets with their own schemas and credentials, keep secrets out of the repository, a CI workflow that builds changed dbt models against production state and fails on contract breaks and failed verify checks, a deploy workflow with rollback, breaking changes through model versions and deprecation dates, infrastructure as code, recovery from a bad write, and retiring a table |
| `/modeling-conventions` | lay out staging, intermediate, and marts and check what each layer reads, keep a dimension's history with a dbt snapshot and test it, choose a BigQuery partition column, granularity, clustering, and `require_partition_filter`, share conformed dimensions across marts, and hold every model and column to a description standard |
| `/data-protection` | classify every field and handle it by class, least-privilege roles with dbt grants, row access policies, column restriction and keyed hashing, an access log, retention, and erasing one person from every layer, snapshot, and time-travel window |
| `/source-landing` | pick how to extract from a source, land each delivery unchanged in an append-only raw table with a receipt and the evidence of its extraction, and check that every delivery arrived |
| `/ingest-patterns` | build an incremental load that survives reruns, duplicates, late rows, deletes, and schema drift, and backfill the days it missed in bounded batches |
| `/incident-triage` | find the first layer where a wrong, late, or missing number goes wrong, and hand the cause to the skill that fixes it |
| `/in-your-own-words` | play back your goal and the problem before the agent starts |
| `/sharpen` | make a task deeper, not bigger, by naming what a top expert would do and what would show the result is right, then rewrite the prompt to ask for that |
| `/reframe` | learn the expert words for what you're building, including terms borrowed from neighboring fields with checked sources, then get your description rewritten with them |
| `/figure-it-out` | design a rigorous, auditable playbook for a task no bundled playbook fits |
| `/show-me-your-work` | log decisions to a reviewable tsv decision trail |
| `/blast-radius` | find what a change could break beyond the diff and prove safety by running code |
| `/recall` | catch up on recent working context from chat history, live state, and the shared record |
| `/ketchup` | catch up on everything in this chat since your last message, with an executive summary for each action item |
| `/ketchup-video` | get the `/ketchup` catch-up as a short silent video of slides, with the calls waiting on you as text under it |
| `/setup-dstack` | configure dstack per-role model choices |
| `/poteto-help` | answer a question about dstack with the prompt to send and the file the answer came from |
| `/unslop` | clean up writing by removing AI tells |
| `/no-comments` | strip comments before review, fix the accepted findings, encode claimed constraints |
| `/create-verification-skill` | generate a project-local verification skill and feature map |
| `/maintain-verification-skill` | re-sync a drifted verification skill and its feature map |
| `/create-formal-verification-skill` | generate a project-local skill that formally verifies one high-risk property |
| `/maintain-formal-verification-skill` | re-sync a formal verification after the code it covers changed |
| `/statechart` | check a TLA+ model and draw it as a Mermaid statechart, with the shortest path to each state that breaks a rule |
| `/deslop` | deslop a diff before commit |
| `/babysit` | monitor an open PR, fix CI/comments, keep it merge-ready |
| `/thermo-nuclear-review` | audit a branch's changes for bugs, breakage, security issues, devex regressions, and feature-gate leaks |
| `/thermo-nuclear-code-quality-review` | extremely strict maintainability audit |
| `/thermos` | run both thermo-nuclear reviews as parallel subagents and synthesize their findings |
| `/make-pr-easy-to-review` | clean noisy history and improve PR description before review |
| `/fix-ci` | find failing PR checks, inspect logs, apply focused fixes |
| `/fix-merge-conflicts` | non-interactively resolve merge conflicts, validate, finalize |
| `/get-pr-comments` | fetch and summarize review comments from the active PR |
| `/what-did-i-get-done` | summarize authored commits over a user-chosen period |

## Claude Code support

dstack ships to Claude Code only (2.1.292 or later). The skills use Claude tool names and model defaults, and the plugin installs automatic routing.

### Automatic routing

The plugin's `SessionStart` hook loads a short [routing instruction](../plugins/dstack/hooks/session-start-context.md) on startup, resume, clear, and compact. It tells the agent to invoke `dstack:de-mode` when a task meets any of these:

- It touches more than one model, table, or pipeline file, or changes a signature other files call.
- It changes an existing table's schema, grain, keys, or partitioning.
- It adds or changes the definition of a metric.
- A number is wrong, late, slow, or expensive, and the cause is not yet known.
- It handles personal or sensitive data, or data that leaves the company (a mart or table for an outside party, an export, a feed to another team's tool). `de-mode` sends it to `data-protection`.

An edit to an incremental model is never a smaller task: the agent invokes `dstack:ingest-patterns` and reads the model's strategy and filter before the edit.

When a number is wrong or late and the cause is a source that stopped, a freshness check on that source is a required step of the fix: the agent adds it and quotes `dbt source freshness` failing on the stopped data, before it calls the incident closed (`incident-triage` section 6).

Personal or sensitive data, and data that leaves the company (a mart for an outside party, an export), is not a smaller task: the agent invokes `dstack:data-protection` before any SQL.

Other smaller tasks, such as one new column on a non-incremental model that nothing downstream reads and that holds no personal data, proceed directly. The full skill loads when invoked, and explicit user instructions take precedence.

To disable routing, run `setup-dstack` and turn it off, write `session hook: off` in `dstack-models.md`, or set `DSTACK_SESSION_HOOK=off` in the environment. A project can commit `.claude/dstack-models.md`, which replaces the user's sheet in that project.

### Plain words and approval modes

The user does not name skills. `de-mode` matches what they say, in any language, to a skill or playbook with [intent-map.md](../plugins/dstack/skills/de-mode/references/intent-map.md). The Japanese reverse lookup for users is [docs/ja/troubleshooting-map.md](ja/troubleshooting-map.md). A test keeps the two files naming the same skills.

The hook also injects the approval mode after the routing text. `judgment-only` (default) asks only at a stop point and where only a human can decide. `confirm-each` also asks before each skill, each playbook step, and each Guided path gate. Both keep every stop point. The mode is the first of: the user's words in the session, `DSTACK_APPROVAL_MODE`, the first `approval mode:` line of `dstack-models.md` (the key is found in any letter case, also as `approval-mode`), and the default. Only the exact line `approval mode: judgment-only` selects the default; any other value, and any line that names the key in another shape (indented, no colon), selects `confirm-each`. `session hook: off` stops the injection of both the routing text and the mode, and then `de-mode` resolves the mode itself in the same order. The per-skill behavior table is [approval-modes.md](../plugins/dstack/skills/de-mode/references/approval-modes.md).

### Windows

On Windows, Claude Code runs a shell-form hook through Git Bash, and through PowerShell when it finds no Git Bash ([hooks reference](https://code.claude.com/docs/en/hooks#exec-form-and-shell-form)). Git Bash comes with [Git for Windows](https://git-scm.com/downloads/win), and `CLAUDE_CODE_GIT_BASH_PATH` points Claude Code at one it does not find on its own. A `git` from another distribution, such as MSYS2, does not count.

The command in `hooks/hooks.json` reads correctly in both shells. Bash runs `hooks/session-start.sh` and exits. PowerShell reads the shell lines as a block comment and runs `hooks/session-start.ps1`, the script's native twin, through `powershell -ExecutionPolicy Bypass -File`, so a restrictive execution policy does not stop it. Both scripts honor the same sheet and `DSTACK_SESSION_HOOK` switches, and the Windows CI job runs the command through each shell.

Checked with Claude Code 2.1.268 on Windows, in an empty git repository, both with Git Bash (`CLAUDE_CODE_GIT_BASH_PATH` set) and without it: the SessionStart hook exited 0 and its output matched `hooks/session-start-context.md` byte for byte after line endings.

## Configuration and dependencies

Invoke [setup-dstack](../plugins/dstack/skills/setup-dstack/SKILL.md) to choose models for each role. It detects available models, confirms the choices, and writes an override sheet.

For design comparisons and reviews, choose distinct models available to you. The default panel uses different Claude models.

Install dependencies for the workflows you use:

| Dependency | When you need it |
| --- | --- |
| GitHub CLI, `gh` | PR monitoring and shipping. The bundled `watch-pr` requires GitHub CLI 2.48 or later to read all pages of check suites. |
| Bun | The bundled `watch-pr` scripts. Their bootstrap installs script dependencies on first run. |
| `plugin-dev` | Claude Code skill-authoring guidance used by `automate-me`, `reflect`, and `de-mode`. |

Install the Claude Code skill-authoring companion with:

```text
/plugin marketplace add anthropics/claude-plugins-official
/plugin install plugin-dev@claude-plugins-official
```

Those authoring workflows need `plugin-dev` for their guidance; other workflows do not.

Playbooks use the runtime's task-tracking tools or an uncommitted `todo.md` checklist. For Claude Code, the repository documents `CLAUDE_CODE_ENABLE_TODO_TOOLS=1`; see [platform adaptation](../plugins/dstack/skills/de-mode/SKILL.md#platform-adaptation).

Use [create-verification-skill](../plugins/dstack/skills/create-verification-skill/SKILL.md) to record how the agent should run and check your project, following the [driver policy](../plugins/dstack/skills/de-mode/SKILL.md#non-negotiables).

## Maintenance

### Repository layout

```text
.claude-plugin/marketplace.json    Claude Code marketplace
plugins/dstack/
  .claude-plugin/plugin.json      Claude Code plugin manifest
  skills/                         Skills, references, and scripts
  agents/                         Claude Code subagent definitions
  hooks/                          SessionStart routing (shell and PowerShell)
tools/                            Generation and validation
tests/                            Repository checks
Dockerfile                        Test image (pinned bun)
```

Skills-only installs use `plugins/dstack/skills/`. Agent references and license files are included under `de-mode/references/`.

### Generated files and checks

The [generator](../tools/generate.mjs) updates versions, model defaults, the override-sheet role list, and portable reference files. It also fails when the [slash-command table](#slash-commands) and the public skills disagree, when a skill link or prose path does not resolve, when a model name sits outside a generator-owned region, and when the plugin layout or hooks file breaks a rule.

[Documentation fact tests](../tests/readme-facts.test.mjs) check the skill counts. The table parser requires the header `| command | use it when |`.

Run the generator and repository tests in the test image:

```shell
docker build -t dstack-test .
docker run --rm -v "$PWD:/w" -w /w dstack-test sh -c 'bun tools/generate.mjs && bun test tests/'
```

or with a local Bun 1.4.4: `bun install --frozen-lockfile`, `bun tools/generate.mjs`, `bun test tests/`.

CI runs the same checks, plus the Windows hook and worktree-audit tests on a Windows runner, the vendored Bun tools, shell scripts, and workflows. See [CONTRIBUTING](../CONTRIBUTING.md) for the flow.

### Attribution

dstack is a fork of [pstack-claude](https://github.com/michael-denyer/pstack-claude) at `abedb40`, which ports Lauren Tan's pstack from Cursor to Claude Code. See [NOTICE.md](../NOTICE.md) for the provenance table and [LICENSE](../LICENSE) for the copyright lines. [NOTICE-skills.md](../NOTICE-skills.md) is the notice for skills-only installations.
