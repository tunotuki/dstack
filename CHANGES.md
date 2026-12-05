# CHANGES

This file is the release changelog, with one `## <version> - <title>` entry per release, newest first. The history of the upstream project, up to pstack-claude 0.9.162, is kept in [`docs/UPSTREAM-CHANGES.md`](docs/UPSTREAM-CHANGES.md).

## 0.7.0 - Ingest patterns

- Added `ingest-patterns`. It starts from five facts about the source (key, order column, load column, delete signal, lateness), picks the dbt incremental strategy, and writes the `is_incremental()` filter on the load time or on the event time with a lookback. It ranks each batch to the latest row per key, because `merge` resolves a key only against the target. For a full-row feed it filters on the load column and keeps a row only when it is newer than the stored row, so a re-sent file cannot roll a row back and a late new key is not missed. It applies a change feed with tombstones ordered by the commit sequence and drops changes older than the stored row. It sets `on_schema_change: fail`, and backfills a microbatch model in bounded `--event-time-start`/`--event-time-end` commands with a done-partitions log. `references/compare-periods.sql` compares a source's and a target's keys per period, so a missed late row names its day. `references/models.md` holds the tested models, and `references/bigquery.md` the BigQuery behavior from the documentation, none of it run on BigQuery.
- `tests/dbt/ingest_scenarios.py` runs each pattern on the new `tests/fixtures/ingest-events` fixture with dbt-duckdb, delivery by delivery, from the failing variant to the passing one: an `append` model with a `>=` filter doubles a row on a rerun, a `merge` model without ranking differs from its rebuild and inserts a twice-sent key twice, a filter on the event date misses a late row that a lookback or the load time catches, ordering a change feed by arrival or hard-deleting leaves wrong orders, and microbatch's lookback counts back from today, so late March rows wait for a backfill. On dbt-duckdb, `on_schema_change: ignore` drops a new column silently with `delete+insert` and fails with a Binder Error with `merge`. The CI dbt job runs it. `tests/ingest-patterns-sql.test.mjs` runs `compare-periods.sql` on SQLite.
- `docs/coverage-matrix.md` marks rows I1 to I4 and T2 as covered, and I5 as still partial (no contract artifact with the producer).
- The package now has 88 skill directories: 56 public skills and 32 principle leaves.

## 0.6.0 - Quality watch, SQL unslop, SQL reviewer, incident triage

- Added `quality-watch`, adapted from `create-verification-skill`. It writes a project-local `verify-<pipeline>` skill that builds the pipeline into a scratch target the run owns, checks the tables readers use, and keeps each check's rows as evidence after cleanup. `references/checks/` ships four check templates (`grain`, `null-rate`, `reconcile`, `freshness`), each returning rows with an `ok` column. `references/example/verify-dbt-shop/` is a generated skill for a dbt project on DuckDB, with a Python helper that runs the checks through `dbt show`. `references/bigquery.md` covers a scratch dataset per run.
- Added `sql-unslop`, adapted from `unslop`. Fifteen numbered rules for SQL, and `references/same-result.sql`, which counts the rows only one of two queries returns, duplicates included, so a rewrite that changes the result is caught.
- Added `incident-triage`. It writes the symptom as two numbers, measures a conserved quantity at every layer from source to reader with `references/layer-bisect.sql`, names the first layer where it changes, attributes the moved rows with definition-grill's comparison, and hands the cause to `test-first-data`, `definition-grill`, or the owner.
- Added the agent `sql-reviewer`. It reviews a SQL diff for grain and joins, rerun safety, and scan cost, and reports only findings a query proved.
- `de-mode` routes a finished data change to the repository's `verify-<pipeline>` skill or to `quality-watch`, an incident with an unknown cause to `incident-triage`, written SQL to `sql-unslop`, and a SQL diff to `sql-reviewer`.
- `tests/dbt/scenarios.py` copies the example verify skill into the dbt-shop fixture and runs the commands in its SKILL.md as written. On the shipped model, `fct_orders__reconcile_to_staging` fails with a gap of 2100 while the `unique` test passes. After the fix all six checks pass, and the evidence of both runs survives cleanup. The same file runs the `sql-unslop` worked example, the `incident-triage` worked example, and the `sql-reviewer` proof queries on DuckDB. `tests/quality-skills-sql.test.mjs` runs the new SQL on SQLite.
- The package now has 87 skill directories: 55 public skills and 32 principle leaves.

## 0.5.0 - Test-first data, schema diff, lineage impact, cost check

- Added `test-first-data`, adapted from `tdd`. It picks the check that measures the defect (a dbt unit test for logic, a data test for the grain, a model contract for the shape, a reconciliation for totals), runs it in a development target to see it fail with the predicted diff, then fixes and reconciles against the old build. `references/` holds the dbt and Dataform forms.
- Added `schema-diff`. It snapshots a table's columns before and after a change and classifies each difference as `breaks_readers`, `breaks_writers`, `breaks_positional`, `changes_cost`, or `additive`. `references/` ships the diff SQL and snapshot queries for DuckDB and BigQuery. It also gates dbt's contract check with `--warn-error-options`, because dbt Core 1.12.7 reports a breaking change to an unversioned contracted model as a warning and exits 0.
- Added `lineage-impact`, adapted from `blast-radius`. It lists readers with dbt selectors and exposures, looks for the readers dbt does not know (BI tools, scheduled queries, other projects, DAGs, views), and proves the change's one safety fact with definition-grill's comparison SQL on the builds before and after. A BigQuery query lists who read a table from `INFORMATION_SCHEMA.JOBS`.
- Added `cost-check`. It dry-runs the bytes before a scan, gates them on the project's scan budget, and after the run classifies each estimate against the actual bytes (`as_estimated`, `below_estimate`, `above_estimate`, `cache_hit`, `not_run`, `not_estimated`). It works in bytes and embeds no prices.
- `de-mode` routes a schema change to `schema-diff` and `lineage-impact`, a wrong number or a logic change to `test-first-data`, and a large or surprising scan to `cost-check`.
- Kept `principle-type-system-discipline`, `principle-test-behavior-not-implementation`, and `principle-minimize-reader-load`, which phase C left for this release to decide. `test-first-data` cites the test principle instead of absorbing it, code beside the models (DAGs, ingestion, tooling) still needs the type principle, and chains of views and CTEs that only forward are reader load. Their index entries now say so.
- `tests/fixtures/dbt-shop` is a synthetic dbt project with a shipping fee counted once per order line. `tests/dbt/scenarios.py` runs it on dbt Core 1.12.7 with DuckDB, from the failing check to the passing one for `test-first-data`, `lineage-impact`, and `schema-diff`, in a new CI job. `tests/data-skills-sql.test.mjs` runs the schema-diff and cost-check SQL on SQLite. Nothing runs against BigQuery, and the skills mark every BigQuery statement that was read but not run.
- The package now has 84 skill directories: 52 public skills and 32 principle leaves.

## 0.4.0 - Definition and requirements grilling

- Added `definition-grill`, which interviews the user about a business term or metric, settles each conflict between two definitions with rows from a real query, and records the result in `GLOSSARY.md`, `METRICS.md`, and `docs/decisions/`. Its `references/` ship the comparison as SQL: `check-keys.sql` rejects a duplicate or null key, and `compare-definitions.sql` puts each key in one class (`only_in_a`, `only_in_b`, `period_differs`, `amount_differs`, `same`) with its row count and amounts.
- Added `data-modeling-docs`, which keeps the three ledgers while the data model is discussed: business terms in `GLOSSARY.md`, one section per metric in `METRICS.md`, and hard-to-reverse platform decisions in `docs/decisions/`, with a format file for each.
- Added `requirements-grill`, which turns a data request into a spec by interviewing for the decision it serves, delivery, grain, metrics, freshness, history, sources, sensitive data, failure impact, and cost. A metric name hands off to `definition-grill`.
- Imported `grilling` from Matt Pocock's skills unchanged. `definition-grill` and `requirements-grill` run their interviews by its rounds.
- `de-mode` routes a metric definition to `definition-grill` and an underspecified data request to `requirements-grill`.
- A synthetic shop in `tests/fixtures/conflicting-revenue` holds two revenue models that disagree, and `tests/definition-grill.test.mjs` runs the shipped SQL on it.
- The package now has 80 skill directories: 48 public skills and 32 principle leaves.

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
