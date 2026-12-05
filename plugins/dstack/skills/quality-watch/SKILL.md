---
name: quality-watch
description: "Generate a project-local verify-<pipeline> skill that builds a data pipeline into a scratch target and proves its tables with numbers: grain, null rates, reconciliation across layers, and the newest period's content, and, once the pipeline runs in production, a read-only watch that runs the checks against production with the load's age, volume, and accepted ranges. Use for /quality-watch, \"make a verify skill for this pipeline\", or when a dbt, Dataform, or SQL pipeline has no scripted way to prove a change beyond a green build."
---

# Quality watch

A green build says the SQL ran. It does not say the numbers are right. This skill writes a project-local skill, `.claude/skills/verify-<pipeline>/`, that builds the pipeline into a scratch target the run owns, runs check queries against the tables readers use, and keeps the rows those queries return as evidence. `<pipeline>` is the dbt project name, or the name the repository uses for the pipeline, written in lowercase letters, digits, and hyphens, because a skill name allows nothing else: the dbt project `dbt_events` gets `verify-dbt-events`. In a repository with several pipelines, write one skill per pipeline. The **reconcile-the-count** and **state-the-freshness** principle skills are what the checks measure. You write the generated skill for the next agent, which will read it cold, mid-task, with no memory of this one.

## 1. Interview the repository, not the user

Answer these from the code and the configuration, and ask the user only what you cannot observe:

- **Engine and tool.** dbt (`dbt_project.yml`), Dataform (`workflow_settings.yaml`, or `dataform.json` before Dataform core 3.0.0), or scheduled SQL, and the warehouse it runs on.
- **Targets.** Which profile, target, or environment is production, and which writes somewhere the run can own. Read where each target's dataset, schema, or file comes from. A target that reads an environment variable can point at scratch without editing the profile.
- **Features.** The tables a reader uses: marts, dbt exposures, tables a dashboard or another team reads. Each becomes one feature.
- **Grain and keys.** For each feature, what one row is and the key that names it, from `unique` tests, model contracts, and the SQL. The **declare-the-grain** principle skill.
- **Conserved quantities.** An amount or a count that must arrive unchanged across each layer boundary for the same filter: line amounts from staging to orders, completed-order totals from orders to daily revenue.
- **Time.** The column that says which period a row belongs to, and the deadline its readers have, if any.
- **Data.** What a scratch build reads: seeds, a sample dataset, a development copy. If no development data exists for a feature, say so in that feature's Gotchas. Never point the run at production data to fill the gap.
- **Isolation.** Whether two runs can build side by side. A run builds into its own dataset, schema, or file. It never builds into a shared development dataset another person uses, and never into production. If the profile cannot be pointed at a scratch location without editing the user's profile, stop and report that. Do not generate a skill that writes to a location the run does not own.

If the project does not build as-is, fix that or report it precisely before generating. A skill written against a broken build teaches wrong steps. Check the build against a scratch location, never against the project's default target: on an engine that creates its database on connect, even `dbt debug` against the default target creates a file in the project, and on a warehouse the default target can be shared or production.

## 2. Generate the skill

Write `.claude/skills/verify-<pipeline>/SKILL.md` with YAML frontmatter, `name: verify-<pipeline>` and a `description` that names the pipeline, its engine, and when to reach for it. Without frontmatter the skill never registers, and with `disable-model-invocation` the model cannot call it. Write these sections, each grounded in what the interview found, with no placeholder left:

- **Launch:** the exact command that builds the pipeline into the run's scratch target, and how to tell it is ready. Ready means the build and the project's own tests exited 0 on data the checks can measure, not that a connection opened. Launch refuses to start when the scratch location already exists. Write the tool's own artifacts (dbt's `target/` and `logs/`) under the scratch location too.
- **Doctor:** one read-only check that answers "is this build worth checking?". The target resolves to the scratch location and to nothing else, compared with the resolved path or dataset the tool reports, not with a configuration file's text alone. Authentication works, the tool versions are recorded, and every feature's table exists in scratch. On an engine that creates a database when it connects, prove the routing before the first connection.
- **Drive:** run the check queries through the repository's own client, so the run reads what the project reads. For dbt that is `dbt show --inline "<sql>" --output json --limit -1`, which resolves `ref()` to the scratch target on any adapter. Otherwise use the warehouse's client, such as `bq query --use_legacy_sql=false --format=json` on BigQuery. Drive takes a feature name and runs only that feature's checks, or runs every check without one. It exits non-zero when any check fails.
- **Evidence:** a directory outside the scratch location, named per run, that holds the build log, the doctor output, and each check's returned rows. State the proof standard in the skill. The rows are the proof, and a green build is not.
- **Cleanup:** delete the scratch location this run created, by the exact name Launch recorded. Never delete by pattern, and never delete a dataset the run did not create. Keep the evidence and confirm it still exists after the deletion. Add the local scratch and evidence locations to `.gitignore`, so a run leaves `git status` clean.
- **Helpers:** a script that does Launch, Doctor, Drive, and Cleanup is the usual helper, so each step is one command that works in a fresh shell. Make it executable and show every invocation in the skill body. Write it in a language the project already needs. A dbt project already has Python.

## 3. Write the checks

Fill the templates in [`references/checks/`](references/checks/). Each returns rows with an `ok` column of 1 or 0, and the generated Drive passes a check only when it returns at least one row and every `ok` is 1. Write one file per feature and check, `checks/<feature>__<check>.sql`, and leave the template unedited apart from its placeholders.

| template | measures | fill with |
| --- | --- | --- |
| [grain.sql](references/checks/grain.sql) | row count, null keys, repeated keys | the table and its key expression |
| [null-rate.sql](references/checks/null-rate.sql) | the share of nulls in one column | the table, the column, and the highest share readers accept |
| [reconcile.sql](references/checks/reconcile.sql) | the totals of a conserved quantity on both sides of a layer boundary, and the gap | a SELECT of `amount` on each side, with the same filters, and a tolerance |
| [freshness.sql](references/checks/freshness.sql) | the newest period on both sides, and the amount in it | a SELECT of `period` and `amount` on each side, and a tolerance |

Every feature gets a grain check. Every layer boundary that a feature's numbers cross gets a reconciliation against the layer below it, not only against its neighbour: a reconciliation between two wrong tables passes. A feature with a deadline gets a freshness check, and a check of the newest period's age against the clock when readers have a deadline. Every check fails on an empty table, because a check over no rows proves nothing. A null amount fails a reconciliation, because `sum()` skips it.

Tolerance is 0 for integer amounts. For a floating-point amount, state the tolerance and why in the check's feature file. A failing check on the project's own data is a finding. Report it. Never raise a tolerance, add a filter, or delete a check to make the run pass.

## 4. Seed the feature map

Create `.claude/skills/verify-<pipeline>/features/README.md`, a table of features with each grain and check, and one file per feature. Each file has four H2s:

- `Sub-features`: the columns and measures the table carries, its grain, and the invariants the checks hold it to.
- `How to get to it (user POV)`: which models and jobs build it, what it reads, and who reads it.
- `Driving it with <helper>`: the drive command for the feature and what each of its checks expects.
- `Gotchas`: what a passing check does not prove, and every missing precondition. A feature whose development data lacks a case the check needs reports a failure with the reason here. Never weaken the check.

## 5. Prove the generated skill before handing it over

Run its own instructions end to end once: Launch, Doctor, Drive one mapped feature, read the evidence, Cleanup. After Cleanup, confirm the evidence still exists at the named location. A cleanup that eats the evidence fails this step. Run the generated cleanup after every failed iteration too, so broken attempts leave no scratch datasets. A generated skill that was never executed is a draft, not a deliverable.

A check that fails on the project's data during the proof does not fail the proof, as long as the failure is real. Report it as a finding, with the rows, and hand it to **incident-triage** or **test-first-data**. A check that fails because the skill is wrong, such as a wrong key or a filter that differs between the two sides, is the skill's bug. Fix it and rerun.

If you proved it in a stand-in for the real target, such as DuckDB in place of the warehouse, a sample in place of production-sized data, or a local profile in place of the CI service account, list every step the stand-in did that the real target will not. Those steps stay unverified until a run on the real target covers them.

## 6. Engine notes

- [`references/bigquery.md`](references/bigquery.md): a scratch dataset per run with a default table expiration, the doctor and cleanup commands, and what costs bytes.
- [`references/example/verify-dbt-shop/`](references/example/verify-dbt-shop/) is a generated skill for a dbt project on DuckDB, with its helper, checks, and feature map. dstack's CI copies it into a synthetic dbt project and runs its commands as written. On the project as shipped, `fct_orders__reconcile_to_staging` fails with a gap of 2100, and the `unique` test on the same table passes.

## 7. Offer the maintenance loop

Point the user at `/maintain-verification-skill` for keeping the checks and the feature map honest as the pipeline changes. It finds a `verify-*` skill under `.claude/skills/`. Suggest a cadence only if they ask.

## 8. Watch production

The checks above prove a change in scratch. Once the pipeline runs in production, the same checks, run against production on a schedule, find what breaks after the merge: a source that stopped, a partial load, a value no reader expects. When the user asks for that, or **pipeline-ops** sends you here, add a `watch` command to the generated skill:

- **`watch.yml`** beside `SKILL.md`: the pipeline, its owner, its runbook file, the production target, the route for each severity, a timeout per check, and the checks to run, each with `severity` (`page` or `ticket`) and `alert` (the runbook section it opens). **pipeline-ops** decides the owner, the severities, and the runbook.
- **The checks it runs.** Production-safe checks only: they select and never write, with no scratch build in front of them. Reuse the feature checks that hold in production, and add the templates below.
- **The helper's `watch` command** runs those checks through `dbt show` (or the warehouse client) against the production target, with a credential that can only read and, on BigQuery, a `maximum_bytes_billed` in its profile. It never launches, builds, or cleans up. It writes each check's rows as evidence, prints one `ALERT <severity> <alert> ... owner=... runbook=<file>#<alert>` line per failed check, reports a check that errors, times out, or returns no rows as the page alert `watch-broken`, and exits 0, 1 (tickets only), 2 (a page), or 3 (broken).

These templates measure what a scratch build cannot show:

| template | measures | fill with |
| --- | --- | --- |
| [age.sql](references/checks/age.sql) | the newest load's age against the clock | a SELECT of `newest_at` and `age_minutes` in the engine's date functions, and the threshold from the freshness promise |
| [volume.sql](references/checks/volume.sql) | one period's row count against the average of the periods before it | a SELECT of `period` and `row_count`, the period to judge (the newest complete one), the number of baseline periods, and the band |
| [accepted-range.sql](references/checks/accepted-range.sql) | values outside the range readers accept | a SELECT of `value`, the bounds, and the rows allowed outside them |

Every source gets an age check on its load column. A freshness check between two layers still passes when neither layer receives rows, so it never finds a stopped source.

[pipeline-ops' example](../pipeline-ops/references/example/ops-shop/) is a complete watch for a dbt project on DuckDB: `watch.yml`, five filled checks, `scripts/watch.py`, and the runbook its alerts point at. dstack's tests stop its source, cut a day short at 10:00, load a day twice, plant a negative amount, and rename the source table, and check that each trips the alert the runbook expects.

Run the watch once against production before handing it over, and give the user the schedule to create. Scheduling it is a production change.
