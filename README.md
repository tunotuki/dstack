# dstack

> **dstack is dormant since 2027-01-02.** Its data skills are frozen, and data work continues in [de-stack](https://github.com/tunotuki/de-stack). An installed dstack keeps working and gets no updates. [How to move](https://github.com/tunotuki/de-stack/blob/main/docs/extraction.md#moving-from-dstack).
>
> **dstack は 2027-01-02 から休止しています。** データ用のスキルは凍結し、今後は [de-stack](https://github.com/tunotuki/de-stack) で続けます。導入済みの dstack はそのまま動きますが、更新はしません。[移り方](https://github.com/tunotuki/de-stack/blob/main/docs/extraction.md#moving-from-dstack)

A skill stack for data engineers, for [Claude Code](https://code.claude.com). dstack is a fork of [pstack-claude](https://github.com/michael-denyer/pstack-claude) (Michael Denyer), which ports [pstack](https://github.com/backnotprop/pstack) by Lauren Tan (poteto) to Claude Code.

Tell Claude what you want to do with your data, or what is wrong, in your own words. dstack works out which of its workflows fits, runs it, and asks you only where a person has to decide. You do not need to know the names of its skills.

> 「昨日から売上の数字がレポートによって違う。原因を調べて」
> "I need a table of orders per customer per month. Where do I start?"
> 「このカラムを消したいけど、何に影響する？」

Each of these starts the right workflow without a skill name: finding the layer where the number first goes wrong, interviewing you about what the table is for, listing every reader of the column. The [Japanese troubleshooting map](docs/ja/troubleshooting-map.md) (困りごとからの逆引き) lists more everyday phrasings and what happens for each.

## Install

Needs Claude Code 2.1.292 or later.

```text
/plugin marketplace add tunotuki/dstack
/plugin install dstack@dstack
```

Run `/dstack:setup-dstack` to choose models per role. Skills are namespaced: `/dstack:de-mode`, `/dstack:architect`, and so on. See the [reference](docs/reference.md) for the command table, the routing hook, and Windows notes.

To try a checkout without installing it, validate the manifests and load it for one session:

```shell
claude plugin validate .
claude --plugin-dir ./plugins/dstack
```

## Use

Work in your data repository as usual and describe what you want. The SessionStart hook makes Claude call `/dstack:de-mode` when a task touches more than one model or table, changes a table's schema, grain, keys, or partitioning, defines or changes a metric, handles personal data or data that leaves the company, or chases a wrong, late, slow, or expensive number whose cause is unknown. `de-mode` matches your words to a workflow with [its map from plain words to skills](plugins/dstack/skills/de-mode/references/intent-map.md) and tells you in one sentence what it is about to do. Small tasks run directly.

### How often it asks

Two approval modes decide how often dstack asks before it acts.

| mode | asks | for whom |
| --- | --- | --- |
| `judgment-only` (default) | only at a stop point or where only a person can decide: a production write, a `DROP` or `DELETE`, a backfill's real run, an IAM change, a deploy, a run over the scan budget, a settled metric definition, a change of scope | most people. Reads, dry runs, builds in a development or scratch target, tests, edits, and generated documents proceed |
| `confirm-each` | also before each skill, each playbook step, and each Guided path gate | people who want to watch every step |

Both modes keep every stop point. Neither lets the agent act where it had to ask before. Set the mode with `approval mode: confirm-each` (or `judgment-only`) in `dstack-models.md`, with `DSTACK_APPROVAL_MODE`, or by saying so in a session; `/dstack:setup-dstack` writes the line. The environment variable beats the sheet, and your words in a session beat both. An unrecognized value counts as `confirm-each`. The full table of what each skill does in each mode is in [approval-modes.md](plugins/dstack/skills/de-mode/references/approval-modes.md).

Turn the routing hook off with `session hook: off` in `dstack-models.md` or `DSTACK_SESSION_HOOK=off`.

## Skills, by situation

Everything above works without this table. It is the reference for when you want to call a skill yourself. Every skill that touches a warehouse reads and dry-runs freely, builds only into a development or scratch target, and stops before a production write, a `DROP` or `DELETE`, a backfill's real run, or an IAM change.

| when | call |
| --- | --- |
| A data request leaves its decision, grain, freshness, or history unstated | `/dstack:requirements-grill` |
| The work is for another team and needs an approved scope, or a requester asks for more after approval | `/dstack:requirements-agreement` |
| A metric is new or changed, or two reports disagree about what a term means | `/dstack:definition-grill`. It records the result in `GLOSSARY.md`, `METRICS.md`, and `docs/decisions/`. |
| A model's logic changes, or a model returns a wrong number | `/dstack:test-first-data`. The failing dbt unit test, data test, or contract runs before the fix. |
| A table's columns, types, or partitioning change | `/dstack:schema-diff`, then `/dstack:lineage-impact` for every reader, including the ones outside dbt |
| A query or a build scans a large or scheduled amount of data | `/dstack:cost-check` |
| A pipeline needs a repeatable proof beyond a green build | `/dstack:quality-watch` once. It writes `.claude/skills/verify-<pipeline>/`, which you then call as `/verify-<pipeline>` after each change. |
| A source is new, or its extraction, raw layer, or delivery records are in question: a delivery is missing, short, repeated, or skipped | `/dstack:source-landing` |
| An incremental model or a load from a source system is new or changed, a table holds duplicates or deleted rows, rows arrive late, or history needs a backfill | `/dstack:ingest-patterns` |
| A pipeline is about to run on a schedule in production, an alert has no owner or runbook, a source stopped and a reader noticed first, or a bill surprised someone | `/dstack:pipeline-ops`. It writes the owner, the freshness promise, the runbook, and the retry and cost settings, and has `quality-watch` add a read-only production watch. |
| A source has personal or sensitive fields, a reader or a service account needs access, a table needs row or column restrictions, someone asks who read a table, or a person asks to be erased | `/dstack:data-protection`. It classifies every column, checks the classes with `check_classification.py`, and writes the grants, policies, retention, and erasure steps for you to apply. |
| A metric or table is about to be read by a dashboard, an extract, or another team, two reports show different numbers for one metric, or a table may no longer be read | `/dstack:data-consumption`. It serves each metric from its one implementation, hands readers a stable surface, writes the consumer contract, and reviews usage to retire unread tables. |
| A dbt project has no development or CI target, CI or deploy is being set up, a contracted model must break, a bad write hit production, or a table is retired | `/dstack:data-delivery`. It sets up dev, ci, and prod targets, gives you a CI workflow and a deploy workflow for GitHub Actions, and walks a breaking change through dbt model versions. |
| A dbt project or a new mart is starting, a model has no obvious layer, a dimension must keep history, a BigQuery table needs a partition column, two marts disagree on what a customer is, or `dbt docs` is empty | `/dstack:modeling-conventions`. It lays out the staging, intermediate, and marts layers, builds a type 2 dimension with a dbt snapshot, picks the partition column, and checks layers, conformed dimensions, and descriptions with `check_conventions.py`. |
| A pipeline is built for a client or another team under a contract, a design document or a delivery checklist is requested, or a hand-over is coming | `/dstack:deliverable-docs`. It gives you the basic design (基本設計書), detailed design (詳細設計書), and delivery checklist (納品チェックリスト) templates in the Japanese delivery convention, each section naming the artifact it is filled from. Not yet used on a real contract. |
| A number is wrong, a table is late, or a run failed, and the cause is unknown | `/dstack:incident-triage` |
| SQL you wrote needs cleaning without changing its result | `/dstack:sql-unslop` |
| A SQL diff needs review | Ask for the `dstack:sql-reviewer` agent on the diff, or let `de-mode` spawn it. It reports only findings it proved with a query. |

## Status

**0.14.0.** The fork is cut down to Claude Code and renamed, with the `de-mode` router, nine data-engineering principles, the grilling skills for requirements and metric definitions, the skills that make a data change safe before it ships (`test-first-data`, `schema-diff`, `lineage-impact`, `cost-check`), the skills that watch and repair it after (`quality-watch`, `sql-unslop`, `incident-triage`, and the `sql-reviewer` agent), how a source is extracted and landed in the raw layer (`source-landing`), incremental loads (`ingest-patterns`), running a pipeline in production (`pipeline-ops`), access and data protection (`data-protection`), how changes reach production (`data-delivery`), the modeling conventions a project is laid out by (`modeling-conventions`), and the design documents and delivery checklist of a contracted pipeline (`deliverable-docs`). `de-mode`'s Guided path playbook takes a pipeline through every stage with one gate per stage, checked against the coverage matrix. Six data-engineering playbooks sit beside it (New model, Metric change, Schema change, Backfill, Incident, Cost issue); the inherited code playbooks stay for code outside the warehouse.

## Develop

The checks run in a pinned container:

```shell
docker build -t dstack-test .
docker run --rm -v "$PWD:/w" -w /w dstack-test sh -c 'bun tools/generate.mjs --check && bun test tests/'
```

The data skills' dbt scenarios run on dbt Core with DuckDB in a second container. Each scenario fails first and then passes, as the skill prescribes:

```shell
docker build -t dstack-dbt tests/dbt
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/scenarios.py
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/duckdb_claims.py
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/ingest_scenarios.py
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/ops_scenarios.py
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/protect_scenarios.py
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/deliver_scenarios.py
docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/model_scenarios.py
```

`duckdb_claims.py` runs, one claim at a time, each statement in the data skills that says what DuckDB or dbt-duckdb does, and checks that the skill's text says what DuckDB did. `ingest_scenarios.py` loads synthetic feeds into the `ingest-events` fixture delivery by delivery and runs each `ingest-patterns` model from the failing variant to the passing one. `ops_scenarios.py` loads the `ops-shop` fixture hour by hour, breaks it (a stopped source, a short day, a doubled day, a bad value, a renamed table), and checks that `pipeline-ops`' example watch raises the alert its runbook expects. `protect_scenarios.py` runs `data-protection`'s classification check on the `protect-shop` fixture, reverses an unkeyed email hash with a candidate list, and erases one customer, showing which layers keep the rows. `deliver_scenarios.py` runs `data-delivery`'s CI and deploy workflow templates step by step on a copy of dbt-shop with dev, ci, and prod targets, plants a fan-out, contract breaks, a failed deploy, and a revert, and walks a model through versions to its retirement. `model_scenarios.py` builds the `model-shop` fixture day by day, breaks its layers, its conformed customer dimension, and its descriptions one at a time, and checks that `modeling-conventions`' checker reports each break; it also changes, deletes, and duplicates customers under a dbt snapshot and joins orders to the version valid when they were placed.

Nothing in the tests runs against BigQuery. The BigQuery commands and queries in the skills come from Google's and dbt's documentation and dbt-bigquery's source. They were run once on 2026-12-05, on synthetic data in a personal sandbox project, with BigQuery CLI 2.1.42, dbt-core 1.12.7, and dbt-bigquery 1.12.4. Each skill says which ran and marks the ones that could not.

The scenarios also copy `quality-watch`'s example `verify-dbt-shop` skill into the fixture and run the commands in its SKILL.md as written: they fail on the fixture's double-counted shipping fee, pass after the fix, and keep the evidence after cleanup.

## Not verified

These are open as of 0.12.0. Each skill marks the statements it was not able to run.

- **BigQuery.** Nothing in the tests runs against BigQuery. The BigQuery statements ran once by hand in a personal sandbox project on synthetic data, the largest table 2 million rows (2026-12-05). Not run there: `lineage-impact`'s `JOBS_BY_ORGANIZATION` path (no organization permission), and the absence of another project's readers from a table owner's `INFORMATION_SCHEMA.JOBS` (one project only). Production-sized data, reservations (capacity pricing), and Dataform on BigQuery were not tried.
- **ingest-patterns on BigQuery.** `ingest-patterns` (0.7.0) ran only on dbt-duckdb. Its BigQuery page (`insert_overwrite`, partition pruning of the incremental filter, the `MERGE` error on duplicate source rows, CDC ingestion, `on_schema_change` on nested columns) is written from the documentation, and the sandbox run above predates it.
- **pipeline-ops in production.** The watch, its alerts, and the runbook ran on dbt-duckdb against a synthetic pipeline. On BigQuery, its check templates, `bytes-billed-today.sql`, freshness by metadata and by `loaded_at_field`, partition expiration, the error reasons, and dbt-bigquery's job timeout ran in a second sandbox run (2026-12-05); custom quotas and budgets did not, for lack of the permissions, and no scheduler (Airflow, Cloud Composer, scheduled queries) or pager was set up.
- **data-protection on BigQuery.** Row access policies, grants, an authorized view, the access log, the time-travel window, and an erasure against time travel and a table snapshot ran in a third sandbox run (2026-12-05). Policy tags, dynamic data masking, and reading Cloud Audit Logs did not, for lack of the permissions, and only one principal could run queries, so a reader limited to an authorized view's dataset was not tried.
- **data-delivery outside the test project.** The CI and deploy workflow templates ran step by step in the dbt test image, not on GitHub Actions: checkout, Python setup, Workload Identity Federation, and Cloud Storage were skipped or stood in for. On BigQuery, recovery from a bad write and the CI build with `--defer` and its schema drop ran in a fourth sandbox run; a CI service account that can only read production was not tried (one principal), and `iac.tf` passed `terraform validate` but was never applied.
- **modeling-conventions on BigQuery.** `require_partition_filter`, pruning by filter shape, partition counts, `persist_docs`, and a snapshot with `scd2-checks.sql` ran in a fifth sandbox run (2026-12-06) on a 20,000-row table. Clustering's block pruning (the table is too small to show it), `hard_deletes` and the check strategy on BigQuery, and `persist_docs` on views were not tried.
- **Guided path.** The Guided path playbook (0.12.0) was checked by `tools/generate.mjs` against the coverage matrix and by reading each check against the skill it cites. No junior-role agent has followed it yet; that is card C1 in `docs/coverage-matrix.md`.
- **Plain-words entry and approval modes.** The map from everyday wording to skills (`intent-map.md`), the Japanese troubleshooting map, and the two approval modes were checked by tests: the hook resolves the mode from the environment and the sheet in `sh` and PowerShell, both modes keep every stop point, and every skill the maps name exists. No agent has followed either mode in a live session, and no real project has used them. Whether the agent picks the right skill from a phrase in the map is untested.
- **DE playbooks.** The six playbooks added in 0.14.0 were checked by `tools/generate.mjs` and by confirming that every skill they name exists. No agent has followed one from start to finish. `cost-check`'s `top-consumers.sql` has not been run on BigQuery.
- **deliverable-docs.** The three templates were written from the other skills' artifacts and checked only for consistency among themselves (chapter numbers, sources, headings). None was used on a real contract; the non-functional targets are the client's to decide.
- **Dataform.** `test-first-data`'s Dataform unit tests and assertions, and a `verify-<pipeline>` skill for a Dataform repository, are written from the Dataform documentation only.
- **dbt.** Everything ran on dbt Core 1.12.7 with dbt-duckdb 1.11.1. dbt v2, the default for new installations, was not tried.
- **SQL on other engines.** The shipped SQL ran on SQLite (bun:sqlite) and DuckDB 2.0.1. `same-result.sql`, `layer-bisect.sql`, `check-keys.sql`, `compare-definitions.sql`, and the `quality-watch` check templates also ran on BigQuery in the sandbox run above.
- **Agents in a live session.** `definition-grill` (0.4.0) ran once in Claude Code against a synthetic project, and `quality-watch` (0.6.0) twice, on a copy of the dbt-shop fixture and on a second synthetic dbt project with a composite key and an intentional filter. Both runs used the `quality-watch` text from before the kebab-case naming, `.gitignore`, and default-target changes; the final text has not run in a live session. Neither skill ran on a real company project or a warehouse. `test-first-data`, `schema-diff`, `lineage-impact`, `cost-check`, `sql-unslop`, `incident-triage`, `ingest-patterns`, `pipeline-ops`, `data-protection`, `data-delivery`, `modeling-conventions`, and the `sql-reviewer` agent were checked by running their SQL and their worked examples, not by a live agent session.
- **Claude Code versions.** The live runs used 2.1.268 on Windows with `--plugin-dir`. The marketplace install ran in a clean Linux Docker container with 2.1.292 (the stated minimum) and 2.1.337, but never on Windows, and no model session ran there (not logged in). Versions below 2.1.292 were not tried.
- **Windows.** The SessionStart hook ran on Windows with and without Git Bash (0.2.0). `quality-watch`'s generated helpers ran on Windows with dbt in a Python virtual environment, in the two live runs. Nothing else in the data skills ran on Windows. The Windows CI jobs cover only the hooks and the worktree audit.
- **Upkeep of a generated verify skill.** `maintain-verification-skill` finds `verify-*` skills, but it was not run on one. A data-specific `maintain-quality-watch` is not written.
- **Inherited pstack skills** that dstack keeps unchanged (`arena`, `interrogate`, `swarm`, the thermos reviewers, the TLA+ skills, and the code playbooks) were not exercised for data work. The `statechart` skill's CI job was removed when the fork was cut down. `docs/reference.md` still names other runtimes ([#8](https://github.com/tunotuki/dstack/issues/8)).

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Copyright lines for Lauren Tan, Michael Denyer, Matt Pocock, and tunotuki are listed there. Imported skills keep their own licenses ([LICENSE-cursor-team-kit](LICENSE-cursor-team-kit), [LICENSE-thermos](LICENSE-thermos), [LICENSE-mattpocock-skills](LICENSE-mattpocock-skills)). [NOTICE.md](NOTICE.md) records where each component comes from, pinned to upstream commits.
