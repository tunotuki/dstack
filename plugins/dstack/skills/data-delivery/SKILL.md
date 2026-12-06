---
name: data-delivery
description: "Set up how a data pipeline's changes reach production: dev, ci, and prod targets with their own schemas and credentials, secrets kept out of the repository, a CI workflow that builds the changed dbt models and their children against production state, fails on a contract break, and runs the verify skill, a deploy workflow that applies a merge and can be rolled back, breaking changes shipped through dbt model versions and deprecation dates, infrastructure as code, recovery from a bad write, and retiring a table. Use when a dbt project has no development or CI target, before the first CI workflow or deploy, when a contracted model must break, after a bad write to production, when a table or pipeline is retired, or for /data-delivery."
---

# Data delivery

Every other data skill assumes that a change is built somewhere other than production first, checked, and then applied on purpose. This skill sets that up: where each build writes, which credential may write where, what runs on a pull request, what runs after the merge, how a breaking change is spread over several merges, and how to undo a bad write or retire a table.

Behavior marked *measured* ran on dbt Core 1.12.7 with dbt-duckdb 1.11.1 in `tests/dbt/deliver_scenarios.py`, on dstack's dbt-shop fixture with the targets of `tests/fixtures/deliver-shop/profiles.yml`, and the quoted output is what that run printed. The two workflow templates ran there step by step, with a stand-in for `gcloud` and without the steps that need GitHub or Google Cloud (checkout, Python setup, authentication). BigQuery behavior is in [references/bigquery.md](references/bigquery.md), each statement marked with whether it ran on BigQuery.

Writing to production, `terraform apply`, IAM changes, dropping a table, and restoring one over its current contents are production changes. Write them down for the user to apply; de-mode's Autonomy section pauses them.

## 1. Separate the environments

| target | writes to | who runs it | credential | reads |
| --- | --- | --- | --- | --- |
| `dev` | one schema (BigQuery dataset) per developer, such as `dbt_<name>`, in a development project | a developer | the developer's own login | sources, or a development copy of them |
| `ci` | one schema per pull request, `ci_pr_<number>`, in a CI project or CI datasets | the CI workflow | a CI service account: write to its own datasets, read production | production, through `--defer` |
| `stg` (optional) | a copy of the production schemas in a staging project | a staging deploy job | a staging deploy service account | sources, or a staging copy of them |
| `prod` | the production schemas | the deploy workflow and the scheduled run | a deploy service account; no person holds standing write | sources |

The separation is the credentials, not the target names. A developer who can write production writes it the day a profile, a macro, or a `--target` flag is wrong, so give people no write on production and let only the deploy service account hold it. *Measured*: with production attached read-only to the `ci` target, a statement on that target that wrote production failed with `Cannot execute statement of type "CREATE" on database "prod" which is attached in read-only mode!`; on BigQuery the same line is the CI service account having Data Viewer, not Data Editor, on production datasets. When you cannot tell which target a command will use, treat it as production.

**Staging.** The per-pull-request `ci` schema is where a change is checked before production, so most dbt projects need no long-lived `stg`. Add one when something outside dbt must be tried against the next release before production gets it: a dashboard or an application that reads the tables, an export to another system, or a check that needs a full build on production-sized sources, which a `state:modified+` CI build does not do. Then the deploy has two jobs on the same commit: build `--target stg` with the staging service account and run the verify skill against it, and only when that job passes, build `--target prod` (a second job with `needs:` and its own `production` environment). Each environment publishes its own manifest. The deploy template has the production job only; the staging job is described here, not templated or run. A `stg` that nobody reads before production is a second production to keep loaded and paid for; leave it out.

Keep each target's location in the profile and read the per-person and per-run part from an environment variable, as [references/profiles.yml](references/profiles.yml) does, so nobody edits the shared profile to get their own schema. A missing variable stops dbt before it connects: *measured*, `Env var required but not provided: 'DELIVER_PROD_DB'`, exit 2.

Check custom schemas before the first build. dbt's default `generate_schema_name` prefixes a model's custom schema with the target's schema. A common override that returns the custom schema alone sends every target to production's schema. *Measured* with `+schema: marts` on the marts:

| `generate_schema_name` | dev | ci | stg | prod |
| --- | --- | --- | --- | --- |
| dbt's default | `dev_marts` | `ci_pr_7_marts` | `analytics_marts` | `analytics_marts` |
| returns `custom_schema_name` alone | `marts` | `marts` | `marts` | `marts` |
| calls `generate_schema_name_for_env` | `dev` | `ci_pr_7` | `analytics` | `marts` |
| custom schema alone when `target.name in ['stg', 'prod']` | `dev_marts` | `ci_pr_7_marts` | `marts` | `marts` |

(`stg` and `prod` are in different projects, so the same schema name in both does not collide.) If production must use the custom schema alone, override it with dbt's built-in `generate_schema_name_for_env`, which does that only when the target is named `prod`. With a `stg` that must have production's layout, name both targets in the override instead, as the last row does, and keep dbt's default for the rest:

```sql
{% macro generate_schema_name(custom_schema_name, node) -%}
  {%- if custom_schema_name and target.name in ['stg', 'prod'] -%}{{ custom_schema_name | trim }}
  {%- else -%}{{ default__generate_schema_name(custom_schema_name, node) }}{%- endif -%}
{%- endmacro %}
```

Confirm the result with `dbt ls --target <target> --resource-type model --output json --output-keys name schema` for every target before anyone builds.

## 2. Keep secrets out of the repository

- No key files and no keys in `profiles.yml`, `dbt_project.yml`, DAG code, or CI settings. On BigQuery use `method: oauth`: a developer's application-default login, and in CI and deploy a short-lived credential from Workload Identity Federation (the `google-github-actions/auth` step in both templates). No service account key exists to leak.
- A value that must be a secret (a password, an API key) comes from an environment variable whose name starts with `DBT_ENV_SECRET_`, set from the CI's secret store or Secret Manager. *Measured*: such a variable referenced in a model was refused at parse (`Secret env vars are allowed only in profiles.yml or packages.yml`); used in a profile's credential field it was printed as `'*****'` by a macro that logged the profile, and appeared in no output, no `target/*.json` artifact, and not in `logs/dbt.log`.
- dbt hides the value in its logs, not wherever you put it. *Measured*: the same variable used as a profile's `schema` was written into `target/manifest.json`, which the deploy workflow uploads to the state bucket and every CI run downloads. Use secret variables only in credential fields.
- Turn on the repository's secret scanning and push protection; do not count on review to catch a key.

## 3. Check every pull request in CI

Copy [references/dbt-ci.yml](references/dbt-ci.yml) to `.github/workflows/` and [references/drop_ci_schemas.sql](references/drop_ci_schemas.sql) to `macros/`, and set the repository variables the file names. For each pull request it:

1. fetches the manifest of the last production deploy (section 4 publishes it);
2. builds `state:modified+`, the changed models and everything downstream of them, into `ci_pr_<number>`, with `--defer` so unchanged parents are read from production, and with `UnversionedBreakingChange` as an error (**schema-diff**);
3. runs the project's `verify-<pipeline>` skill (**quality-watch** writes it), launch then drive, and keeps its evidence;
4. always cleans up the verify build and drops the CI schemas, even when a step failed.

*Measured*, each a run of the workflow's steps:

- **An unchanged pull request** selects nothing (`The selection criterion 'state:modified+' does not match any enabled nodes`), the verify skill reports `6 of 6 checks passed`, and the job passes.
- **A new column on one mart** builds that mart alone in `ci_pr_7`, reading `"prod"."analytics"."fct_orders"`; production is unchanged, and the drop step prints `drop_ci_schemas: dropping ci.ci_pr_7`.
- **A fan-out that every dbt test passes** (the shipping fee counted once per order line) passes the build step and fails the verify step with `5 of 6 checks passed`. Without the verify step, CI would have passed it.
- **A column removed from a contracted model, in the SQL and the YAML**, fails the build step with exit 2 (`Breaking change to contracted, unversioned model fct_orders`); the verify step does not run, and cleanup and the drop do.
- **A column removed from the SQL only, with the YAML unchanged**, fails the build step with exit 1, with and without the approval label below, on `This model has an enforced contract that failed`, listing `customer_id` as `missing in definition`. It is not a breaking change to dbt, because the contract in the YAML did not change, so the label does not apply; the verify step does not run, and cleanup and the drop do.

A deliberate break of an unversioned contracted model passes only when the pull request carries the `contract-break-approved` label, which turns the error back into dbt's warning. *Measured*: the same removal then passed the build step, and the verify step failed on `fct_orders__customer_id_nulls`, the check that reads the removed column; change the verify skill's checks in the same pull request (**maintain-verification-skill**). Add the label only after **lineage-impact** has listed the readers and each has moved; the label is the record that someone checked, and adding or removing it re-runs the job. Prefer a new model version (section 5).

The CI service account needs, on BigQuery: BigQuery User on a CI project of its own (it creates and deletes the `ci_pr_<number>` datasets and the verify skill's scratch datasets there, and runs its jobs there), Data Viewer on the production datasets `--defer` reads, Data Viewer on the source datasets (a changed staging model, and the verify skill's whole-project build, read `source()` directly), and read on the state bucket. The verify skill builds with `--target dev`, so the template's verify step sets `DBT_DEV_PROJECT` to the CI project and `DBT_DEV_USER` to `ci_pr_<number>_verify`, and [references/profiles.yml](references/profiles.yml) reads both; without that, verify would try the development project, where the CI account has no role. [references/iac.tf](references/iac.tf) grants exactly these. A pull request opened before the first deploy has no manifest to compare with; run the deploy once first. The drop step runs even when a step fails, but not when the runner dies; give CI tables an expiration as a backstop ([bigquery.md](references/bigquery.md), not run). On a large project, **cost-check** the CI build: `state:modified+` rebuilds every child in full in the CI schema, incremental models included.

## 4. Deploy after the merge, and roll back

Copy [references/dbt-deploy.yml](references/dbt-deploy.yml). On every push to `main` it builds in production the models the merge changed and their children, compared with the last deployed manifest, and publishes the new manifest only when the build succeeded. The scheduled production run (**pipeline-ops**) keeps building the whole project; the deploy applies a merge without waiting for it. *Measured*:

- The first deploy found no manifest, warned `no deployed manifest; this deploy builds the whole project`, built all four models, and published one.
- A merged change to one mart deployed that mart alone.
- A deploy whose build failed did not run the publish step, so the stored manifest was the one before; the next deploy selected the failed change again along with the new one.
- **Rollback.** A fan-out merged anyway reached production (daily revenue changed); reverting the commit and letting the deploy run rebuilt `fct_orders` and its child, and revenue was the old figure again.

A revert rebuilds what dbt rebuilds from scratch: table models and views. Incremental models and snapshots keep the rows a bad run wrote, and a revert does not take them out (**ingest-patterns** and **data-protection** measure the same behavior for late rows and erasure). For those, restore the data (section 7), then deploy the revert.

Deploy order for a schema change follows **expand-then-contract**: each merge is one deploy, and nothing in a deploy depends on a later one.

Only a run on `main` may act as the deploy service account. The template's job names `environment: production`, but that alone limits nothing: the job's token has the subject `repo:<owner>/<repo>:environment:production`, which carries no branch ([GitHub's OIDC reference](https://docs.github.com/en/actions/reference/security/oidc)), and an environment accepts every branch until you restrict it, so anyone who can push a branch could add a workflow that names the environment and deploy from it. Close both sides:

- In GitHub, restrict the `production` environment to `main` (Settings > Environments > production > Deployment branches and tags > Selected branches and tags). On a private repository this needs GitHub Pro, Team, or Enterprise ([deployment branches and tags](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments#deployment-branches-and-tags)); without it, the next point is the only guard.
- In Google Cloud, let the deploy service account trust only tokens whose subject names the environment and whose `ref` is `refs/heads/main`. A principal belongs to its pool, not to the provider that admitted it, so put that condition on a provider in a pool of its own: [references/iac.tf](references/iac.tf) has a `github-deploy` pool whose provider admits only those tokens, and the deploy template authenticates through it (`GCP_WIF_DEPLOY_PROVIDER`). Not applied; written from the [Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines) page.

The fetch step treats only a manifest that does not exist yet as "build everything". A denied read or an unset `DBT_STATE_BUCKET` fails the job instead: *measured* with the stand-in `gcloud`, both stopped the deploy before the build. The text it matches, `matched no objects`, is from the `The following URLs matched no objects or files` error in the Google Cloud SDK 594.0.1 source (`command_lib/storage/name_expansion.py`), read, not run against a bucket; check it against your `gcloud` version before relying on it.

## 5. Break a contract with model versions

For a contracted model that readers outside dbt use, ship a breaking change as dbt [model versions](https://docs.getdbt.com/docs/mesh/govern/model-versions), one merge per step. *Measured* through the CI and deploy workflows:

1. **Version the model when you first enforce its contract.** Converting an existing contracted model later reads to dbt as deleting it: CI failed with exit 2 on `Contracted model 'model.dbt_shop.fct_orders' was deleted or renamed`, and passed only with the approval label. Give v1 `config: alias: <model>` so it keeps the table readers already use; deployed, production still had one `fct_orders` with the same rows.
2. **Expand: add v2 as a prerelease** (`latest_version: 1`, v2 in `<model>_v2.sql`), and set v1's `deprecation_date`. CI passed and warned `Found a reference to fct_orders.v1, which is slated for deprecation on '2099-01-01` and `A prerelease version 2 is available`. Deployed, `fct_orders` and `fct_orders_v2` both exist.
3. **Move the readers** to `<model>_v2` (inside dbt: `ref('<model>', v=2)`; outside: the new table name), and record each with its date (**lineage-impact**).
4. **Make v2 the latest.** Move v1 to `<model>_v1.sql` first: with v1 still in the unsuffixed `<model>.sql`, bumping `latest_version` failed to parse (`dbt found versioned and unversioned models with the name "fct_orders"`), because the unsuffixed file belongs to the latest version. Every unpinned `ref('<model>')` now reads v2, the verify skill's checks included: the null-rate check on `customer_id` failed CI until it was retired in the same pull request, and then `5 of 5 checks passed`. Deployed, the unpinned `ref('fct_orders')` in `fct_daily_revenue` read `fct_orders_v2`.
5. **Contract: delete v1 after its deprecation date.** Before the date, deleting v1 failed CI with exit 2 (`Contracted model 'model.dbt_shop.fct_orders.v1' was deleted or renamed`), even with the approval label. Once the date had passed, CI warned `Model fct_orders.v1 has passed its deprecation date` until v1 was deleted, and then passed.
6. **Drop v1's table.** dbt does not drop it: after v1 was deleted and deployed, `fct_orders` was still in production, and after the next load `fct_orders_v2` moved by 500 while `fct_orders` did not. It is stale: a reader still on it gets old rows and no error. Retire it with section 8, in the same wave as step 5.

`DeprecatedReference` and `UpcomingReferenceDeprecation` can be made errors in CI with `--warn-error-options` (*measured*, exit 2), but that blocks every pull request that touches a reader during the migration window; leave them as warnings and track the readers instead.

## 6. Infrastructure as code

Write in code, reviewed like the models, everything the pipeline needs that dbt does not create: the projects and datasets, the service accounts and their roles (**data-protection**, section 2), the Workload Identity Federation pool and provider limited to the repository, the state bucket, the scheduler, and the alert routes. [references/iac.tf](references/iac.tf) is a Terraform starting point for the environments above. Not applied: it passed `terraform validate` only, and `terraform apply` is a production change that pauses for the user.

dbt then creates only tables and views. Grants on them stay in dbt `grants` (**data-protection**); dataset-level access stays in Terraform. Do not manage one binding in both: each will undo the other.

## 7. Recover from a bad write

DuckDB keeps no history; on BigQuery, recovery depends on time travel, and the window closes. See [references/bigquery.md](references/bigquery.md) for each command and what ran.

- **Before a risky write** (a backfill, a manual `UPDATE`, a `--full-refresh`), take a table snapshot with an expiration, and write its name in the change.
- **After a bad write**, stop the writers first (pause the schedule), so a later run does not write over the evidence. Then read the table as it was with `FOR SYSTEM_TIME AS OF` a time before the write, compare it with the current table, and restore: from the snapshot, from time travel, or, for a dropped table, with `bq cp <dataset>.<table>@<epoch milliseconds> <dataset>.<table>`.
- Time travel covers 7 days by default and 2 at the least; then 7 days of fail-safe that only Google support can restore. It does not restore metadata (descriptions, row access policies), and on a table that has or had row access policies only a principal with `bigquery.rowAccessPolicies.overrideTimeTravelRestrictions` may use it ([time travel](https://cloud.google.com/bigquery/docs/time-travel)).
- Restoring over a table replaces it, which drops its row access policies (**data-protection**, section 3); re-create them in the same step.
- After restoring a model, the next dbt run must not undo it: restore the upstream too, or rebuild the model from restored sources.

## 8. Retire a table or pipeline

dbt never drops a relation, so retiring one is a checklist, not a deleted file:

- [ ] **Readers.** **lineage-impact** for readers in dbt and outside it, and **data-protection**'s `table-access-log.sql` to show no reads over a window the owner agrees (30 days, or a full reporting cycle). *Measured*: deleting `fct_daily_revenue` while the `daily_revenue_dashboard` exposure depends on it failed to parse, naming both; remove the exposure only once its owner has moved.
- [ ] **Schedule.** Stop the schedule, sensors, and alerts that run or watch it, and remove its section from the runbook (**pipeline-ops**).
- [ ] **Code.** Delete the model, its YAML, tests, and exposures, deploy, and confirm the deploy did not drop the table: *measured*, it stays.
- [ ] **Grants and infrastructure.** Revoke its grants, and remove its datasets, service accounts, and scheduled queries from the infrastructure code.
- [ ] **Data.** Archive what the retention decision keeps (**data-modeling-docs**), then set `expiration_timestamp` a few days out rather than dropping at once, so a reader nobody found fails loudly while the table can still be restored. After it expires, time travel and fail-safe keep it 9 to 14 more days.
- [ ] **Leftovers.** Run [references/orphans.sql](references/orphans.sql) on the production schemas to list every relation no dbt node builds. Fill its `owned` placeholder with what dbt builds:

```bash
dbt ls --target prod -q --resource-type model seed snapshot --exclude config.materialized:ephemeral \
    --output json --output-keys schema alias \
  | python3 -c 'import json, sys; print("\n  union all\n  ".join("select %r as table_schema, %r as table_name" % (r["schema"], r["alias"]) for r in map(json.loads, sys.stdin)) or "select %r as table_schema, %r as table_name" % ("", ""))'
```

  Ephemeral models build no relation, so they are left out: a table whose model became ephemeral is listed. With nothing built, the command prints a select that matches no table, so every relation is listed. *Measured*: after the version migration in section 5 it listed `fct_orders` alone, and after `fct_daily_revenue` was retired, both tables. A table it lists is a candidate for this checklist, not something to drop unread.
- [ ] **Docs.** Remove it from the glossary, metrics, and docs, and record the retirement in a decision record.

## 9. Hand over

The pipeline's delivery is set up when:

- [ ] dev, ci, (stg,) and prod resolve to different schemas or projects for every model (the `dbt ls` check in section 1), and only the deploy service account can write production;
- [ ] no key is in the repository, and secrets reach dbt only through `DBT_ENV_SECRET_` variables in credential fields;
- [ ] the CI workflow runs on every pull request, fails on a contract break and on a failed verify check, and drops its schemas;
- [ ] the deploy workflow publishes the manifest CI compares against, and a revert has been rehearsed;
- [ ] contracted models that outside readers use are versioned, each with a deprecation date and a reader list;
- [ ] datasets, service accounts, roles, and the state bucket are in infrastructure code;
- [ ] the runbook names how to recover each table from a bad write within its time-travel window;
- [ ] `orphans.sql` returns no row you cannot explain.

A workflow that never failed on a planted break is unproven: plant one, watch CI fail, and keep the run's link.
