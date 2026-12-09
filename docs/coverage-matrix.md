# Coverage matrix: data engineering concerns x dstack skills

This page answers one question: if a junior engineer follows dstack, which concerns of a robust data pipeline does it cover, and which does it leave them to guess? It lists the concerns from public sources, maps each to the skill text that covers it, ranks the gaps, and proposes the next work. It adds and removes no skill.

- **Updates.** Rows I1 to I5 and T2, the coverage summary, and the skill classification were updated for `ingest-patterns` (0.7.0, [#25](https://github.com/tunotuki/dstack/issues/25)). Rows R2, I6, Q5, Q6, O1 to O5, O8, and G8, the summary, and the classification were updated for `pipeline-ops` and `quality-watch`'s watch (0.8.0, [#27](https://github.com/tunotuki/dstack/issues/27)). Rows R3 and G1 to G5, the summary, and the classification were updated for `data-protection` (0.9.0, [#29](https://github.com/tunotuki/dstack/issues/29)). Rows D1 to D5, O7, C2, and C4, the summary, and the classification were updated for `data-delivery` (0.10.0, [#33](https://github.com/tunotuki/dstack/issues/33)). Rows M2 to M5 and G7, the summary, and the classification were updated for `modeling-conventions` (0.11.0, [#35](https://github.com/tunotuki/dstack/issues/35)). Card B1 is done: the Guided path playbook gates every row of the concern matrix, and the de-mode paragraph under the skill classification and the stage B row below were updated (0.12.0, [#37](https://github.com/tunotuki/dstack/issues/37)). Rows G1 and G5 were updated for sections 8 and 9 of `data-protection` (0.13.0, [#50](https://github.com/tunotuki/dstack/issues/50)). Rows I7 and I8, the summary, and the classification were added for `source-landing` (unreleased, [#74](https://github.com/tunotuki/dstack/issues/74)). Rows U1 to U4, the summary, and the classification were added for `data-consumption` ([#77](https://github.com/tunotuki/dstack/issues/77)). Rows H1 to H3, the summary, and the classification were added for `deliverable-docs` (unreleased, [#71](https://github.com/tunotuki/dstack/issues/71)). The gap ranking and the proposed cards below are kept as written at the snapshot.
- **Snapshot.** `main` at `1f0f9a6`. Every `file:line` is relative to `plugins/dstack/skills/` unless it starts with `plugins/`. Open PRs #18, #20, and #22 edit some cited files (`sql-unslop`, `schema-diff`, `cost-check`, `quality-watch`, `test-first-data/references/dbt.md`, `principle-declare-the-grain`), so line numbers there can move after they merge. No cited claim depends on their changes.
- **Coverage.** **Full**: the skill says what to do and how to check it. **Partial**: the concern is named, but a step, a template, or a check is missing. **None**: no skill text addresses it.
- **Rule for the population.** A concern is in the table only when a source below names it. Where a source names a concern but dstack does not, the row stays, marked None.
- **Scores** in the gap ranking are the author's judgment, not measurements.

## Sources

| id | source | what it contributes |
| --- | --- | --- |
| DAMA | DAMA-DMBOK knowledge areas: [dama.org context diagrams](https://dama.org/dmbok2r-infographics/), [DMBOK framework summary](https://www.damadmbok.org/copy-of-about-dama-dmbok) | Governance, architecture, modeling, storage and operations, security, integration, reference and master data, warehousing, metadata, data quality (accurate, complete, consistent, timely, valid, unique) |
| FoDE | Joe Reis, [The Data Engineering Lifecycle and Undercurrents, 4 Years Later](https://joereis.substack.com/p/the-data-engineering-lifecycle-and) (author of *Fundamentals of Data Engineering*) | Lifecycle: generate, store, ingest, transform, serve. Undercurrents: security, data management, DataOps, data architecture, orchestration, software engineering |
| DBT-STR | [dbt: How we structure our dbt projects](https://docs.getdbt.com/best-practices/how-we-structure/1-guide-overview) | Staging, intermediate, marts layers |
| DBT-INC | [dbt: incremental models](https://docs.getdbt.com/docs/build/incremental-models), [microbatch](https://docs.getdbt.com/docs/build/incremental-microbatch) | `unique_key`, `is_incremental()`, `on_schema_change`, `lookback` for late-arriving records, batch backfill |
| DBT-SNAP | [dbt: snapshots](https://docs.getdbt.com/docs/build/snapshots) | Type 2 slowly changing dimensions |
| DBT-TEST | [dbt: data tests](https://docs.getdbt.com/docs/build/data-tests), [unit tests](https://docs.getdbt.com/docs/build/unit-tests) | `unique`, `not_null`, `relationships`, `severity`, `store_failures`; fixed-row unit tests |
| DBT-CON | [dbt: model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts), [model versions](https://docs.getdbt.com/docs/mesh/govern/model-versions) | Enforced shape, breaking change needs a major version, `deprecation_date` |
| DBT-ENV | [dbt: environments](https://docs.getdbt.com/docs/environments-in-dbt), [continuous integration](https://docs.getdbt.com/docs/deploy/continuous-integration) | Dev and prod environments; CI builds modified models and their children in a staging schema |
| DBT-FRESH | [dbt: source freshness](https://docs.getdbt.com/docs/deploy/source-freshness) | Freshness checks on sources |
| DBT-DOC | [dbt: documentation](https://docs.getdbt.com/docs/build/documentation), [grants](https://docs.getdbt.com/reference/resource-configs/grants) | Model and column descriptions; access grants as config |
| DBT-SL | [dbt: About MetricFlow](https://docs.getdbt.com/docs/build/about-metricflow) | Metric logic defined once in a semantic layer |
| ODCS | [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/) | A YAML data contract between producer and consumer |
| BQ-COST | [BigQuery: estimate and control costs](https://cloud.google.com/bigquery/docs/best-practices-costs), [optimize storage](https://cloud.google.com/bigquery/docs/best-practices-storage) | Dry run, maximum bytes billed, custom quotas, partitioning, table and partition expiration |
| BQ-SEC | [Row-level security](https://cloud.google.com/bigquery/docs/row-level-security-intro), [column-level access control](https://cloud.google.com/bigquery/docs/column-level-security-intro), [data masking](https://cloud.google.com/bigquery/docs/column-data-masking-intro), [audit logs](https://cloud.google.com/bigquery/docs/introduction-audit-workloads) | Row and column controls, masking by policy tag, who did what |
| IAM | [Google Cloud: use IAM securely](https://cloud.google.com/iam/docs/using-iam-securely), [Secret Manager](https://cloud.google.com/secret-manager/docs/overview) | Least privilege at the smallest scope; secrets out of code |
| BQ-REL | [BigQuery: understand reliability](https://cloud.google.com/bigquery/docs/reliability-intro), [time travel and fail-safe](https://cloud.google.com/bigquery/docs/time-travel) | Availability, durability, recovery of deleted or corrupted data |
| BQ-ING | [BigQuery CDC ingestion](https://cloud.google.com/bigquery/docs/change-data-capture), [streaming best-effort de-duplication](https://cloud.google.com/bigquery/docs/write-api-rest), [managing table schemas](https://cloud.google.com/bigquery/docs/managing-table-schemas) | `_CHANGE_TYPE`, `_CHANGE_SEQUENCE_NUMBER`; `insertId` de-duplication is best effort, for up to one minute; add and relax columns |
| LATE | [Dataflow streaming pipelines](https://cloud.google.com/dataflow/docs/concepts/streaming-pipelines), [Beam watermarks and late data](https://beam.apache.org/documentation/programming-guide/#watermarks-and-late-data) | Watermarks, late data |
| LIN | [Dataplex: about data lineage](https://cloud.google.com/dataplex/docs/about-data-lineage) | Platform lineage |
| AF | [Airflow best practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html), [tasks](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html) | No INSERT on re-run (use UPSERT), read and write one partition, DAG tests, staging environment, `retries` |
| IAC | [Infrastructure as Code on Google Cloud](https://cloud.google.com/docs/terraform/iac-overview) | Infrastructure defined in code under version control |
| SRE | [SRE book: service level objectives](https://sre.google/sre-book/service-level-objectives/), [SRE workbook: on-call](https://sre.google/workbook/on-call/) | SLI, SLO, SLA; every alert has a playbook |
| GCP-WAF | [Google Cloud Well-Architected Framework](https://cloud.google.com/architecture/framework) | Pillars: operational excellence, security, reliability, cost, performance |
| SLCP-JCF | IPA, [共通フレーム2013](https://www.ipa.go.jp/publish/qv6pgp000000107j-att/000062659.pdf) | Japanese software life cycle process standard: software architecture design and software detailed design are separate processes with their own outputs, the basis of the 基本設計 and 詳細設計 documents in a delivery |

## Concern matrix

Lifecycle stage: **Req** requirements, **Model** modeling, **Ingest** ingestion, **Xform** transformation, **Test** testing, **Deploy** deployment, **Use** consumption, **Ops** operations, **Retire** retirement. Cross-cutting area: **Sec** security and governance, **Qual** quality, **Cost**, **Rel** reliability and operations, **Chg** change management.

### Requirements

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | Decision, consumer, and delivery stated before design | Chg | DAMA | `requirements-grill/SKILL.md:18-19`, spec block `:32-47`; routed by `de-mode/SKILL.md:28` | Full | None found. The 11 branches and the spec block give one form to fill. |
| R2 | Freshness target and how late data lands | Rel | SRE, DBT-FRESH | `pipeline-ops/SKILL.md` "Write the freshness promise" (SLO form: measured on the load column, threshold, miss, objective, who is told); `requirements-grill/SKILL.md:23`; `principle-state-the-freshness/SKILL.md:9-15` | Full | The form is filled once per promise in the runbook (`pipeline-ops/references/example/ops-shop/RUNBOOK.md`). Whether the objective is met over 30 days is not computed by any check. |
| R3 | Sensitive data identified at intake | Sec | DAMA, BQ-SEC | `requirements-grill/SKILL.md:26` (the question); `data-protection/SKILL.md` "Classify every field" (four classes, the handling of each, `meta.classification` and `meta.audience` in the dbt YAML, `data-protection/references/check_classification.py`) | Full | The check compares the YAML with the built columns and fails closed (measured: a column added in SQL only is `UNCLASSIFIED`, a declared model that was not built is `NOT_IN_CATALOG`, a missing or misspelled audience is reported). Whether an aggregate's groups are small enough to single out a person is not checked. |
| R4 | Metric definition, one place | Qual | DBT-SL, DAMA | `principle-define-once/SKILL.md:9-15`; `definition-grill/SKILL.md:21-36`; `data-modeling-docs/METRICS-FORMAT.md:29-40`; `de-mode/SKILL.md:27` | Full | Where the one implementation lives (a mart model or a semantic layer) is not discussed. |
| R5 | Business glossary | Qual | DAMA | `data-modeling-docs/SKILL.md:12-18`, `GLOSSARY-FORMAT.md` | Full | None found. |
| R6 | Cost budget agreed before build | Cost | BQ-COST | `requirements-grill/SKILL.md:28`; `cost-check/SKILL.md:15` | Full | None found. |
| R7 | Requirements document the requester approves (purpose, scope, out of scope, terms, promises, acceptance criteria) | Chg | DAMA | `requirements-agreement/SKILL.md` section 1; `requirements-agreement/references/requirements-doc.md` | Full | Whether the acceptance criteria are strict enough is the requester's judgment; the skill requires each one to be a check that can fail, and no tool tests that. |
| R8 | Approval gates (requirements, design, acceptance) with evidence on record | Chg | DAMA | `requirements-agreement/SKILL.md` section 2 | Full | The evidence is a link or a pasted reply in the document. No tool verifies that the approver wrote it. |
| R9 | Scope change assessed, re-estimated, and approved before work starts | Chg | DAMA | `requirements-agreement/SKILL.md` section 3; `requirements-agreement/references/change-request.md` | Full | The effort figures are estimates the author marks as such. Whether a request is a change or a defect is a judgment the record must justify from the baseline line. |

### Modeling

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| M1 | Grain and key declared and tested | Qual | DAMA, DBT-TEST | `principle-declare-the-grain/SKILL.md:9-15`; `de-mode/SKILL.md:25`; `plugins/dstack/agents/sql-reviewer.md:14` | Full | None found. |
| M2 | Layering (staging, intermediate, marts) | Chg | DBT-STR | `modeling-conventions/SKILL.md` "Layers" (what each layer does and may read, folder and naming, materialization per folder); `modeling-conventions/references/check_conventions.py` (`LAYER`, `NO_LAYER`, `NAMING` from `manifest.json`) | Full | Measured on dbt-duckdb: `dbt build --select` built every broken variant (exit 0), and the checker reported each one; a `base_` model under staging passes. Moving an existing project onto the layers is one model at a time, not templated. |
| M3 | History: snapshot or restate, slowly changing dimensions | Qual | DBT-SNAP | `modeling-conventions/SKILL.md` "Keep history: a type 2 dimension" (snapshot on the source, timestamp versus check strategy, `hard_deletes`, the source key test, the point-in-time join, the current dimension from the history); `modeling-conventions/references/scd2-checks.sql` (two current rows, overlapping ranges); `requirements-grill/SKILL.md:24`; `data-modeling-docs/DECISION-FORMAT.md:40` | Full | Measured on dbt-duckdb day by day; on BigQuery the snapshot and `scd2-checks.sql` ran, `hard_deletes` and the check strategy did not. Type 2 from a change feed is left to ingest-patterns. |
| M4 | Partitioning and clustering choice | Cost | BQ-COST | `modeling-conventions/SKILL.md` "Partition and cluster a BigQuery table" (column, granularity, clustering, `require_partition_filter` and what it breaks, filters that prune); `modeling-conventions/references/partition-profile.sql`; `modeling-conventions/references/bigquery.md` (ran on BigQuery); `principle-price-the-scan/SKILL.md:9` | Full | The `require_partition_filter` effects and pruning ran on a 20,000-row table; clustering's block pruning needs a larger table and was not measured. |
| M5 | Reference and master data (conformed dimensions) | Qual | DAMA | `modeling-conventions/SKILL.md` "Conformed dimensions" (`meta: {conformed: true}`, shared flags in the dimension, `relationships` tests); `check_conventions.py` (`BYPASSES_DIMENSION` against the dimension's declared `entity`, `NO_ENTITY`, `ENTITY_NOT_UPSTREAM`) | Full | Measured on dbt-duckdb, including a mart that reads another entity the dimension also uses (not reported). Master data management outside the warehouse (a golden record across source systems) is out of scope. |
| M6 | Hard-to-reverse decisions recorded | Chg | DAMA | `data-modeling-docs/SKILL.md:80-88`; `DECISION-FORMAT.md` | Full | None found. |

### Ingestion

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| I1 | Incremental load strategy (merge, partition replace, microbatch) and its filter | Rel | DBT-INC, AF | `ingest-patterns/SKILL.md` "Pick the strategy", "Write the filter" (incremental build compared with a rebuild by `sql-unslop/references/same-result.sql`); `ingest-patterns/references/models.md`; `principle-rerun-safely/SKILL.md:11`; `plugins/dstack/agents/sql-reviewer.md:15` | Full | Verified on dbt-duckdb only. `insert_overwrite` and the partition pruning of the filter on BigQuery are written from documentation (`ingest-patterns/references/bigquery.md`). |
| I2 | Late-arriving data | Qual | LATE, DBT-INC | `ingest-patterns/SKILL.md` "Write the filter" (load-time filter, lookback), "Find the rows a load missed" (`ingest-patterns/references/compare-periods.sql`); `principle-state-the-freshness/SKILL.md:9,13` | Full | `compare-periods.sql` returns an `ok` column, so the production watch (`quality-watch/SKILL.md` "8. Watch production") can run it on a schedule; the example watch does not include it. |
| I3 | De-duplication of source rows (at-least-once delivery, re-sent files) | Qual | BQ-ING, DAMA | `ingest-patterns/SKILL.md` "Keep the latest row per key" (batch ranking, load-column filter, and the check against the stored row, each run on a re-sent file and a late new key); `sql-unslop/SKILL.md:26` (tiebreaker) | Full | None found. |
| I4 | Change data capture (inserts, updates, deletes, ordering) | Rel | BQ-ING | `ingest-patterns/SKILL.md` "Apply a change feed" (sequence order, stale changes, tombstones); `ingest-patterns/references/bigquery.md` (BigQuery CDC ingestion, not run) | Full | Purging old tombstones is stated as a rule, not given as a job. |
| I5 | Source contract and upstream schema drift | Chg | ODCS, DBT-CON, DBT-INC | `ingest-patterns/SKILL.md` "Set on_schema_change"; `principle-contract-the-schema/SKILL.md:9-15`; `test-first-data/SKILL.md:16` | Partial | The `on_schema_change` rule is written and measured. There is still no contract artifact agreed with the producer. |
| I6 | Source freshness check | Rel | DBT-FRESH | `pipeline-ops/SKILL.md` "Watch production" (`dbt source freshness` as the build's gate, the age check on every source); `quality-watch/references/checks/age.sql`; `pipeline-ops/references/bigquery.md` (metadata versus `loaded_at_field`) | Full | Measured on dbt-duckdb and, for metadata versus `loaded_at_field` freshness and `age.sql`, on BigQuery. |
| I7 | Extraction pattern per source: change feed, API pull, file drop, SaaS export, stream, with its cursor, order, duplicate, delete, and schema-change handling | Rel | BQ-ING, ODCS | `source-landing/SKILL.md` sections 1 to 3 (five questions to the source, the pattern table, per-pattern rules for the cursor, order, duplicates, deletes, and the first run) | Partial | Every rule is a design rule: no pattern ran against a real source or a warehouse, and where a rule depends on a source's behavior the skill says to confirm it in that source's documentation. |
| I8 | Raw landing contract: append-only raw layer, a receipt per delivery, evidence of when and how it was extracted, and detection of a missing, short, repeated, or skipped delivery | Rel | DAMA, DBT-INC | `source-landing/SKILL.md` sections 4 to 6 (raw table naming and grain, the underscore columns, the receipt, extraction evidence, a re-extraction as a new delivery); `source-landing/references/landing-checks.sql` | Full | `landing-checks.sql` ran on SQLite on synthetic deliveries (`tests/source-landing-sql.test.mjs`), not on DuckDB or BigQuery. The layout is a design rule. The check trusts the source-side count in the receipt, and it cannot see a run that never started; the skill pairs it with a freshness check on the receipts. |

### Transformation

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | Idempotent writes | Rel | AF | `principle-rerun-safely/SKILL.md:9-15`; `principle-make-operations-idempotent/SKILL.md:9-15`; `plugins/dstack/agents/sql-reviewer.md:15` | Full | None found. |
| T2 | Backfill as its own operation | Rel | DBT-INC, AF | `ingest-patterns/SKILL.md` "Backfill" (window, price, done-partitions log, one period first, bounded commands); `principle-backfill-on-purpose/SKILL.md:9-15`; real run pauses at `de-mode/SKILL.md:102` | Full | The tested procedure is for microbatch models and rebuilds. Airflow backfill is not covered. |
| T3 | Join fan-out and SQL correctness | Qual | DBT-TEST | `principle-declare-the-grain/SKILL.md:11`; `sql-unslop/SKILL.md:15,23`; `plugins/dstack/agents/sql-reviewer.md:14` | Full | None found. |
| T4 | Readable SQL | Chg | DBT-STR | `sql-unslop/SKILL.md` rules 1-13 | Full | None found. |

### Testing

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| Q1 | Unit tests on model logic | Qual | DBT-TEST | `test-first-data/SKILL.md:12-21`; `test-first-data/references/dbt.md` | Full | None found. |
| Q2 | Data tests on keys and relationships | Qual | DBT-TEST | `test-first-data/SKILL.md:15`; `test-first-data/references/dbt.md:37` | Full | None found. |
| Q3 | Reconciliation across layers | Qual | DAMA | `principle-reconcile-the-count/SKILL.md:9-15`; `quality-watch/SKILL.md:40-49`; `de-mode/SKILL.md:30` | Full | None found. |
| Q4 | Contract enforcement on outputs | Chg | DBT-CON | `test-first-data/SKILL.md:16`; `test-first-data/references/dbt.md:57`; `schema-diff/SKILL.md:15-22` | Full | None found. |
| Q5 | Quality dimensions beyond keys (validity ranges, accepted values, volume and distribution changes) | Qual | DAMA | `quality-watch/references/checks/volume.sql`, `accepted-range.sql`; `quality-watch/SKILL.md` "8. Watch production"; `pipeline-ops/SKILL.md` "Watch production" | Full | A day cut short and a day loaded twice fail the volume check while every dbt test passes (measured). Distribution shape beyond the row count and a range is not checked. |
| Q6 | Test severity policy (fail or warn, store failures) | Rel | DBT-TEST | `pipeline-ops/SKILL.md` "Severity and routing" (block, page, ticket; `severity: error` and `warn`, `store_failures`); `schema-diff/SKILL.md:18-22` | Full | `error_if` and `warn_if` thresholds are not discussed. |

### Deployment

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| D1 | Environment separation (dev, stg, prod) | Rel | DBT-ENV, AF | `data-delivery/SKILL.md` "Separate the environments" (dev, ci, optional stg, and prod targets separated by credentials, one schema per developer and per pull request, when a long-lived stg is worth keeping and the stg-then-prod deploy order, the `generate_schema_name` check per target, including an override that gives stg production's layout); `data-delivery/references/profiles.yml`; `de-mode/SKILL.md:102` (unknown target is production) | Full | Measured on dbt-duckdb, where a read-only attach stands in for the CI credential; stg was measured for schema resolution only. The stg deploy job is described, not templated or run. A CI service account limited to reading production was not tried on BigQuery (one principal). |
| D2 | CI for data changes (build modified models and children in a CI schema) | Chg | DBT-ENV | `data-delivery/SKILL.md` "Check every pull request in CI"; `data-delivery/references/dbt-ci.yml` (`state:modified+` with `--defer`, `UnversionedBreakingChange` as an error, the verify skill, `drop_ci_schemas.sql`); `schema-diff/SKILL.md:18-20` | Full | The workflow's steps ran in the dbt test image, not on GitHub Actions (checkout, authentication, and Cloud Storage were skipped or stood in for). The `--defer` build and the schema drop also ran on BigQuery. CI cost on a large project is left to cost-check. |
| D3 | Deploy to production (order, after-merge run, rollback) | Rel | DBT-ENV, GCP-WAF | `data-delivery/SKILL.md` "Deploy after the merge, and roll back", "Break a contract with model versions"; `data-delivery/references/dbt-deploy.yml` (publishes the manifest only after a successful build) | Full | A revert restores table models (measured); incremental models and snapshots need the data restored first (section 7). Blue-green deploys (build aside, then swap) are not covered. |
| D4 | Infrastructure as code (datasets, IAM, schedules) | Chg | IAC | `data-delivery/SKILL.md` "Infrastructure as code"; `data-delivery/references/iac.tf` (datasets, CI and deploy service accounts, Workload Identity Federation, the state bucket); `de-mode/SKILL.md:102` pauses `terraform apply` | Partial | `iac.tf` passed `terraform validate` and was never applied. Schedulers, scheduled queries, and alert routes are named but not templated. |
| D5 | Secrets and credentials | Sec | IAM, AF | `data-delivery/SKILL.md` "Keep secrets out of the repository" (no keys, `method: oauth` with Workload Identity Federation, `DBT_ENV_SECRET_` only in credential fields, measured) | Full | Loaders and DAG code outside dbt get the rule, not a worked Secret Manager example. |

### Consumption

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| U1 | Defined metrics and terms served to consumers from one place, with no second definition | Qual | DBT-SL, DAMA | `data-consumption/SKILL.md` section 1 (serving surface ladder: a column of the implementing mart, a semantic layer, a consumer-side field only for a number outside `METRICS.md`; the compare proof); `definition-grill/references/compare-definitions.sql` | Full | Adding a semantic layer to a project that has none is left to the user. Definitions kept in a consumer's own workbooks are found by the search and listed with their owners, not edited. |
| U2 | Stable surface for BI and extracts (published marts, enforced contract, exposure, deprecation notice) and the handover checks | Chg | DBT-CON, DBT-DOC | `data-consumption/SKILL.md` section 2; `data-delivery/SKILL.md` section 5 (model versions); `lineage-impact/references/dbt.md` (exposures) | Full | dbt enforces `access` on `ref` only, so a reader in the warehouse is bounded by grants alone. No tool checks that a BI tool points at the published datasets. |
| U3 | Consumer contract (who, for what, freshness and quality, terms, personal data, change notice, owners, agreement) | Chg | ODCS, DAMA, BQ-SEC | `data-consumption/SKILL.md` section 3; `data-consumption/references/consumer-contract.md`; `data-protection/SKILL.md` sections 1 and 9 | Full | The template is Markdown, not an ODCS file, and nothing validates it. The consumer's agreement is a pasted reply or link, which no tool verifies. A release outside the organization stops for the user. |
| U4 | Usage feedback: who reads what, unread tables, and the decision to fix or retire | Rel | DAMA, BQ-SEC | `data-consumption/SKILL.md` section 4; `data-consumption/references/unused-tables.sql` (ran on SQLite, `tests/data-consumption-sql.test.mjs`); `data-consumption/references/bigquery-reads.sql` (not run) | Full | The BigQuery job history misses reads that create no job, other projects, and cached results, so `unused` is a candidate. The read extraction is not run on BigQuery. |

### Operations

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| O1 | Orchestration (dependencies, schedules, sensors) | Rel | FoDE, AF | `pipeline-ops/SKILL.md` "Retries and timeouts" (order by data: loader, freshness gate, build, watch); `principle-rerun-safely/SKILL.md:15` | Partial | The freshness gate is measured (`dbt source freshness` exits 1, `dbt build` exits 0 on a stale source). No DAG, sensor, or DAG test was written or run. |
| O2 | Retries and timeouts | Rel | AF | `pipeline-ops/SKILL.md` "Retries and timeouts" (retry by failure class, bounded inside the freshness threshold, `dbt retry`); `pipeline-ops/references/bigquery.md` (error reasons, dbt-bigquery `job_retries`, `job_execution_timeout_seconds`); `principle-rerun-safely/SKILL.md:9-15` | Full | Airflow's retry settings are cited, not run. A transient BigQuery error was not observed, so dbt-bigquery retrying one was read from its source. |
| O3 | Production data monitoring against the freshness and quality promise | Qual | SRE, DBT-FRESH, DAMA | `quality-watch/SKILL.md` "8. Watch production"; `pipeline-ops/SKILL.md` "Watch production"; `pipeline-ops/references/example/ops-shop/` (`watch.yml`, `scripts/watch.py`) | Full | The scheduled watch ran on dbt-duckdb only. Creating the schedule is left to the user. |
| O4 | Alerting and who responds | Rel | SRE | `pipeline-ops/SKILL.md` "Severity and routing" (owner, route, and runbook section on every alert line; exit codes 0-3) | Full | Delivery to a pager or chat is the scheduler's; grouping repeated pages is named, not built. |
| O5 | Runbook per pipeline and per alert | Rel | SRE | `pipeline-ops/SKILL.md` "Write the runbook"; `pipeline-ops/references/runbook-format.md`; `pipeline-ops/references/example/ops-shop/RUNBOOK.md` | Full | None found. The example's first step ran against the stopped pipeline and named the last hour that loaded. |
| O6 | Incident diagnosis | Rel | DAMA | `incident-triage/SKILL.md:12-62`; `de-mode/SKILL.md:31` | Full | None found. |
| O7 | Recovery of deleted or corrupted data | Rel | BQ-REL | `data-delivery/SKILL.md` "Recover from a bad write" (snapshot before a risky write, stop the writers, time travel, `bq cp` of a dropped table, the limits); `data-delivery/references/bigquery.md` (all three restores ran on BigQuery) | Full | Fail-safe recovery and undeleting a dataset are from the documentation. DuckDB has no equivalent, so the dbt tests do not cover it. |
| O8 | Cost controls beyond one query (quotas, budgets, storage) | Cost | BQ-COST | `pipeline-ops/SKILL.md` "Cost guards on a schedule"; `pipeline-ops/references/bytes-billed-today.sql`; `pipeline-ops/references/bigquery.md`; `cost-check/SKILL.md:15` | Full | Custom quotas and budgets are written from the documentation; the sandbox's service account cannot set them. |

### Security and governance (cross-cutting)

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| G1 | PII classification and handling | Sec | DAMA, BQ-SEC | `data-protection/SKILL.md` "Classify every field" (drop, aggregate, keyed hash, restrict per class), "Restrict and mask columns" (keyed hash measured against a candidate list), "Anonymous or pseudonymous" (dropped, keyed hash, deterministic and random encryption, and a surrogate key compared by reversibility, linkability, and joins; when a field is still personal data; `references/group-size.sql`; key handling) | Full | Deterministic and random encryption and keyed hashes under two keys were measured on BigQuery; `group-size.sql` ran on SQLite only. Tokenization through a vault service, Sensitive Data Protection de-identification, and Cloud KMS wrapped keysets are from the documentation, not run. Which group size is enough is left to the user. |
| G2 | Least-privilege access to datasets | Sec | IAM, DBT-DOC | `data-protection/SKILL.md` "Least privilege" (role and scope per principal, dbt `grants`); `data-protection/references/bigquery.md` (grants, revokes, and the session-user gap ran on BigQuery); `de-mode/SKILL.md:102` (IAM changes pause) | Full | Writing the roles as infrastructure code is left to A4. A reader with access to an authorized view's dataset only was not tried (one principal could query). Applying `grants` needs `bigquery.tables.setIamPolicy`, which Data Editor lacks; written from the IAM role reference, not run (the sandbox account owned its datasets). |
| G3 | Row-level and column-level security, masking | Sec | BQ-SEC | `data-protection/SKILL.md` "Restrict rows", "Restrict and mask columns"; `data-protection/references/bigquery.md` (row access policies, the `TRUE` filter for DML, what replaces a table's policies, dbt post-hooks, the authorized view, all ran on BigQuery) | Full | Policy tags and dynamic data masking are written from the documentation; the sandbox account cannot create taxonomies or data policies. The policy-less window between a `table` model's replace and its post-hook, and the policies `--full-refresh` drops, are read from dbt-bigquery's source, not run. |
| G4 | Audit logging (who read or changed what) | Sec | BQ-SEC | `data-protection/SKILL.md` "Audit" (questions, owner, log retention in the runbook); `data-protection/references/table-access-log.sql` (ran on BigQuery); `lineage-impact/SKILL.md:36` | Full | `table-access-log.sql` covers jobs run in one project and region; readers in other projects, Storage Read API and `tabledata.list` reads are missing, and the skill says so. `JOBS_BY_ORGANIZATION`, Cloud Audit Logs and log sinks are written from the documentation; the sandbox has no organization and its account cannot read logs. |
| G5 | Retention and deletion (expiration, erasure requests) | Sec | BQ-COST, BQ-REL, DAMA | `data-protection/SKILL.md` "Retention", "Erase one person" (inventory, resolve the person to every key, source owner, delete by key in incremental models and snapshots, `references/erasure-proof.sql`, time travel and snapshots, backups, exports, and downstream copies), "Design a table so one person is one delete" (vertical split, one keyset per person, overwrite in place and its conditions); `data-modeling-docs/DECISION-FORMAT.md:38`; `pipeline-ops/references/bigquery.md` (expiration) | Full | Measured on dbt-duckdb (incremental models and snapshots keep the rows, delete by key removes them, a re-sending source brings them back) and on BigQuery (time travel and a table snapshot keep a deleted row; a split table erased by one delete; an overwrite that time travel still returned; crypto-shredding, where the deleted keyset came back through time travel). Fail-safe is from the documentation. Cloud KMS wrapped keysets were not run, and the proof for an overwrite checks `is not null`, not the key. |
| G6 | Lineage | Chg | LIN, DBT-DOC | `lineage-impact/SKILL.md:26-56`; `lineage-impact/references/dbt.md:32-49` (exposures) | Full | Full for change impact. A platform lineage catalog is out of scope. |
| G7 | Documentation of models and columns | Chg | DBT-DOC, DAMA | `modeling-conventions/SKILL.md` "Describe every model and column" (the minimum, grain first, doc blocks, `persist_docs`); `check_conventions.py` (`UNDESCRIBED_MODEL`, `NO_GRAIN`, `UNDESCRIBED_COLUMN` from `catalog.json`, fails closed); `data-modeling-docs/SKILL.md:12-16` (glossary, metrics, decisions) | Full | The check proves a description exists and states the grain, not that it is useful. `persist_docs` ran on BigQuery for a table, not for views or nested columns. |
| G8 | Ownership and stewardship | Sec | DAMA | `pipeline-ops/SKILL.md` "Name the owner" (dbt `meta.owner` or `group`, `watch.yml`, runbook); `data-modeling-docs/METRICS-FORMAT.md:39` (metric owner); `requirements-grill/SKILL.md:25` (source owner) | Full | Stewardship beyond an owner address (data domains, a steward role) is not covered. |

### Change management and retirement

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | Schema change of a shared table | Chg | DBT-CON, BQ-ING | `principle-expand-then-contract/SKILL.md:9-13`; `schema-diff/SKILL.md:8-37`; `lineage-impact/SKILL.md:26-56`; `de-mode/SKILL.md:25` | Full | None found. |
| C2 | Model versions and deprecation dates | Chg | DBT-CON | `data-delivery/SKILL.md` "Break a contract with model versions" (six merges from versioning to dropping v1's table, each measured through the CI and deploy workflows); `schema-diff/SKILL.md:22` | Full | `latest_version_pointer` (dbt 1.12) is not discussed. |
| C3 | Metric definition change another team reads | Chg | DBT-SL | `definition-grill/SKILL.md:53`; `de-mode/SKILL.md:102` | Full | None found. |
| C4 | Retiring a table or pipeline | Retire | DAMA, DBT-CON | `data-delivery/SKILL.md` "Retire a table or pipeline" (checklist); `data-delivery/references/orphans.sql` (relations no node builds); `principle-expand-then-contract/SKILL.md:9` | Full | Measured on dbt-duckdb: dbt leaves the table, and an exposure blocks deleting the model it reads. `orphans.sql` did not run on BigQuery. |

### Deliverables

| id | concern | area | sources | dstack coverage (file:line) | coverage | where a junior gets stuck |
| --- | --- | --- | --- | --- | --- | --- |
| H1 | Basic design document (基本設計書) | Chg | SLCP-JCF, GCP-WAF, DAMA | `deliverable-docs/SKILL.md`; `deliverable-docs/references/basic-design.md` (architecture, data flow, table and metric lists, access and security, operations, non-functional requirements with the basis of each figure) | Full | Written from the template, not run on a real contract. The non-functional targets are the client's decision; the skill records them and marks an unmeasured one as assumed. |
| H2 | Detailed design document (詳細設計書) | Chg | SLCP-JCF | `deliverable-docs/references/detailed-design.md` (table definitions generated from `catalog.json`, transformation logic, schedule, quality checks, recovery steps) | Full | Written from the template, not run on a real contract. A contract may name these documents differently; the writer matches its names. |
| H3 | Delivery checklist with evidence, open items, and hand-off notes (納品チェックリスト) | Chg | SLCP-JCF, DAMA | `deliverable-docs/references/delivery-checklist.md` (deliverables, verification evidence, design-to-system checks, open items, hand-off notes, sign-off) | Full | A ticked item needs a link or quoted output; nothing checks that automatically. |

## Coverage summary

| stage | Full | Partial | None |
| --- | --- | --- | --- |
| Requirements (R1-R9) | 9 | 0 | 0 |
| Modeling (M1-M6) | 6 | 0 | 0 |
| Ingestion (I1-I8) | 6 | 2 | 0 |
| Transformation (T1-T4) | 4 | 0 | 0 |
| Testing (Q1-Q6) | 6 | 0 | 0 |
| Deployment (D1-D5) | 4 | 1 | 0 |
| Consumption (U1-U4) | 4 | 0 | 0 |
| Operations (O1-O8) | 7 | 1 | 0 |
| Security and governance (G1-G8) | 8 | 0 | 0 |
| Change and retirement (C1-C4) | 4 | 0 | 0 |
| Deliverables (H1-H3) | 3 | 0 | 0 |
| **Total (65)** | **61** | **4** | **0** |

dstack is strong where the work is a change to SQL in a repository: grain, tests, reconciliation, schema change, lineage, metric definitions, scan cost, and, since 0.7.0, incremental loads. Since 0.8.0 it also covers running a pipeline in production: the watch, the freshness promise, alerts, runbooks, retries, and cost guards, since 0.9.0 access and data protection: classification, least privilege, row and column restrictions, audit, retention, and erasure, since 0.10.0 delivery: environments, CI, deploy and rollback, model versions, recovery, and retirement, since 0.11.0 modeling conventions: layers, type 2 history, partitioning, conformed dimensions, and descriptions, and in the next release the documents a contracted pipeline is handed over with (rows H1 to H3). What remains partial is infrastructure code beyond a starting template and the rows named Partial above.

## Skill classification

Every skill directory under `plugins/dstack/skills/` appears once. **DE-core**: a junior building a pipeline needs it. **General**: keep for general development. **Noise**: a junior building a pipeline does not need it, so it is a candidate to hide from the guided path. No skill is removed by this page.

| skill | class | why |
| --- | --- | --- |
| `architect` | DE-core | Two candidate layouts for a schema, grain, key, or partitioning change (de-mode/SKILL.md:25). |
| `blast-radius` | DE-core | Reader search that principle-expand-then-contract names (:11). |
| `cost-check` | DE-core | Dry-run bytes, budget gate, estimate vs actual. |
| `data-modeling-docs` | DE-core | Glossary, metrics, and decision ledgers. |
| `de-mode` | DE-core | Entry router; holds the data non-negotiables (de-mode/SKILL.md:25-32) and the Autonomy pause list (:102). |
| `definition-grill` | DE-core | Settles a metric or term with rows, writes METRICS.md. |
| `grilling` | DE-core | Interview engine both grills call (requirements-grill/SKILL.md:8, definition-grill/SKILL.md:8). |
| `incident-triage` | DE-core | Layer bisect for wrong, late, failed, or missing data. |
| `data-consumption` | DE-core | Serves defined metrics from one place, hands BI and extracts a stable surface, writes the consumer contract, and reviews usage to fix or retire tables (added after 0.14.0). |
| `deliverable-docs` | DE-core | Basic design, detailed design, and delivery checklist templates in the Japanese delivery convention, each section filled from the artifacts of the other skills. |
| `data-delivery` | DE-core | Environments and credentials, secrets, CI and deploy workflows, model versions and deprecation, IaC, recovery from a bad write, retirement (added in 0.10.0). |
| `data-protection` | DE-core | Field classification and its check, least privilege with dbt grants, row access policies, column restriction and keyed hashing, access log, retention, erasure (added in 0.9.0). |
| `source-landing` | DE-core | Extraction pattern per source, the raw landing contract (append-only raw table, a receipt per delivery, extraction evidence), and the check for a missing, short, repeated, or skipped delivery (added after 0.14.0). |
| `ingest-patterns` | DE-core | Incremental strategy and filter, de-duplication, late rows, CDC, schema drift, bounded backfill (added in 0.7.0). |
| `lineage-impact` | DE-core | Readers beyond dbt, proved with a query. |
| `modeling-conventions` | DE-core | Layers and their checker, type 2 dimensions with dbt snapshots, BigQuery partitioning, conformed dimensions, description standard (added in 0.11.0). |
| `pipeline-ops` | DE-core | Owner, freshness SLO, production watch with severities, runbook, retries and timeouts, scheduled cost guards (added in 0.8.0). |
| `maintain-verification-skill` | DE-core | Keeps a generated `verify-<pipeline>` honest (quality-watch/SKILL.md:73-75). |
| `principle-backfill-on-purpose` | DE-core | Data principle. |
| `principle-contract-the-schema` | DE-core | Data principle. |
| `principle-declare-the-grain` | DE-core | Data principle. |
| `principle-define-once` | DE-core | Data principle. |
| `principle-expand-then-contract` | DE-core | Data principle. |
| `principle-explain-the-number` | DE-core | Explains a scan estimate gap (principle-price-the-scan/SKILL.md:11). |
| `principle-fix-root-causes` | DE-core | Where incident-triage puts the fix (incident-triage/SKILL.md:8). |
| `principle-make-operations-idempotent` | DE-core | Parent of rerun-safely (principle-rerun-safely/SKILL.md:9). |
| `principle-price-the-scan` | DE-core | Data principle. |
| `principle-prove-it-works` | DE-core | Parent of reconcile-the-count (principle-reconcile-the-count/SKILL.md:13). |
| `principle-reconcile-the-count` | DE-core | Data principle. |
| `principle-rerun-safely` | DE-core | Data principle. |
| `principle-state-the-freshness` | DE-core | Data principle. |
| `principle-test-behavior-not-implementation` | DE-core | Expected rows come from the requirement (test-first-data/SKILL.md:19). |
| `quality-watch` | DE-core | Generates `verify-<pipeline>` with grain, null-rate, reconcile, freshness checks, and since 0.8.0 its production watch (age, volume, accepted range). |
| `requirements-agreement` | DE-core | Turns the confirmed spec into an approvable requirements document, records approvals at three gates, and prices every scope change before work starts. |
| `requirements-grill` | DE-core | Turns a request into a spec (grain, freshness, history, sensitive data, cost). |
| `schema-diff` | DE-core | Built-schema diff with breaking-change classes. |
| `sql-unslop` | DE-core | SQL readability rewrite proven to return the same rows. |
| `test-first-data` | DE-core | Failing dbt/Dataform check before a model change. |
| `arena` | General | Parallel candidates. |
| `babysit` | General | Drive one PR to mergeable. |
| `benchmark-checklist` | General | Vets a measured number (de-mode/SKILL.md:37). |
| `correct` | General | Turn repeated mistakes into lints or tests. |
| `create-verification-skill` | General | Verification skill for app/CLI code (DAG UIs, internal tools). |
| `deslop` | General | Pre-commit code cleanup. |
| `figure-it-out` | General | Playbook for large or unattended work. |
| `fix-ci` | General | Failing checks. |
| `fix-merge-conflicts` | General | Conflicts. |
| `get-pr-comments` | General | Review comments. |
| `how` | General | Code walkthrough. |
| `in-your-own-words` | General | Goal restatement; cheap check that the agent understood. |
| `interrogate` | General | Adversarial multi-model review. |
| `make-pr-easy-to-review` | General | PR tidy-up. |
| `no-comments` | General | Comment review before review. |
| `poteto-help` | General | Help and skill picker. |
| `principle-attack-the-premise` | General | Core principle. |
| `principle-boundary-discipline` | General | Architecture principle. |
| `principle-build-the-lever` | General | Core principle. |
| `principle-encode-lessons-in-structure` | General | Meta principle. |
| `principle-foundational-thinking` | General | Core principle. |
| `principle-guard-the-context-window` | General | Delegation principle. |
| `principle-laziness-protocol` | General | Core principle. |
| `principle-migrate-callers-then-delete-legacy-apis` | General | Architecture principle. |
| `principle-minimize-reader-load` | General | Core principle; also applied to SQL (de-mode/SKILL.md:55). |
| `principle-model-the-domain` | General | Architecture principle. |
| `principle-never-block-on-the-human` | General | Delegation principle; bounded by the Autonomy pause list. |
| `principle-outcome-oriented-execution` | General | Core principle. |
| `principle-redesign-from-first-principles` | General | Core principle. |
| `principle-separate-before-serializing-shared-state` | General | Architecture principle. |
| `principle-sequence-verifiable-units` | General | Verification principle. |
| `principle-subtract-before-you-add` | General | Core principle. |
| `principle-type-system-discipline` | General | For DAG, ingestion, and tooling code (de-mode/SKILL.md:76). |
| `recall` | General | Context recovery. |
| `setup-dstack` | General | Model sheet; needed to run at all. |
| `show-me-your-work` | General | Decision trail for long runs (de-mode/SKILL.md:42). |
| `swarm` | General | Parallel workers. |
| `tdd` | General | Failing test first for non-SQL code (DAG, ingestion scripts). |
| `teach` | General | how + why for a person. |
| `technical-writing` | General | Docs and PR text standard. |
| `thermo-nuclear-review` | General | Security and correctness audit of a branch. |
| `unslop` | General | Prose cleanup. |
| `why` | General | Decision history. |
| `automate-me` | Noise | Builds a personal -mode skill from transcripts; advanced customization. |
| `bro` | Noise | Plain-language restatement; overlaps teach and unslop. |
| `create-formal-verification-skill` | Noise | Formal verification generator; rare in pipeline work. |
| `ketchup` | Noise | Chat catch-up; useful to an operator, not a step in building a pipeline. |
| `ketchup-video` | Noise | Video catch-up; no data engineering step uses it. |
| `maintain-formal-verification-skill` | Noise | Pairs with the above. |
| `principle-exhaust-the-design-space` | Noise | Its trigger is a novel UI interaction or architecture (:3); architect already asks for two layouts on data changes. |
| `reflect` | Noise | Edits skills from transcripts; maintainer tool, not a builder step. |
| `reframe` | Noise | Vocabulary coaching; overlaps grilling for a junior. |
| `sharpen` | Noise | Prompt rewriting; a junior needs the path, not prompt tuning. |
| `statechart` | Noise | TLA+ model checking of a state machine; rare in pipeline work. |
| `thermo-nuclear-code-quality-review` | Noise | 201-line application maintainability audit; sql-reviewer and sql-unslop cover SQL. |
| `thermos` | Noise | Runs both thermo reviews; inherits the above. |
| `typescript-best-practices` | Noise | TypeScript only; data pipelines here are SQL and Python. |
| `what-did-i-get-done` | Noise | Commit summary over a period; reporting, not building. |

Totals: DE-core 38, General 43, Noise 15, all 96 (the directory count on `1f0f9a6`, plus `ingest-patterns`, `pipeline-ops`, `data-protection`, `data-delivery`, `modeling-conventions`, `requirements-agreement`, `source-landing`, `data-consumption`, and `deliverable-docs`).

The de-mode index carries the same mix. Its playbook list (`de-mode/SKILL.md:134`) names 22 playbooks, of which Visual parity, Trace forensics, Runtime forensics, Hillclimb, and Eval come from application work, and its non-negotiables route UI shipping and managed-platform deploys (`de-mode/SKILL.md:36,40`). A junior reads all of it before the first data step. Since 0.12.0, de-mode routes a new pipeline and a junior to the Guided path playbook (`de-mode/playbooks/guided-path.md`), which names only the skills its checks need and none of the Noise skills; `tools/generate.mjs` fails when it names one. The playbook list now has 23 entries and stays in de-mode for other work.

## Gaps ranked

Score = incident size (1 to 3) x frequency (1 to 3), author's judgment. Every Partial or None row in the matrix (36 rows) appears in exactly one gap below and in exactly one stage A card. Full rows need no stage A card; B1 gates them as they stand.

| rank | gap | rows | size | freq | score | card | why it ranks here |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Production monitoring, freshness promise, alerting, runbooks | O3, O4, O5, G8, R2, I6 | 3 | 3 | 9 | A2 | Every pipeline eventually stops or goes partial. Today a reader finds it first: no freshness target has an owner to tell (R2), and no check reads the real source (I6). |
| 2 | Ingestion mechanics: incremental strategy, de-duplication, late data, CDC | I1, I2, I3, I4 | 3 | 3 | 9 | A1 | Every new pipeline starts here, and duplicates or lost deletes corrupt every layer above. |
| 3 | Environments, CI/CD, IaC, secrets | D1, D2, D3, D4, D5 | 3 | 2 | 6 | A4 | A junior with one shared target writes to production. The skills' safety assumes a development target exists. |
| 4 | Access control: PII, least privilege, row and column security, audit | G1, G2, G3, G4, R3 | 3 | 2 | 6 | A3 | A leak is the largest single incident and is legal, not only technical. |
| 5 | Orchestration and retry policy | O1, O2 | 2 | 3 | 6 | A2 | Every scheduled pipeline needs it. Idempotence already limits the damage of a bad retry. |
| 6 | Quality dimensions and test severity | Q5, Q6 | 2 | 2 | 4 | A2 | A half-loaded day passes every current template. |
| 7 | History and slowly changing dimensions | M3 | 2 | 2 | 4 | A5 | Restated history is expensive to fix later. |
| 8 | Layering, partitioning choice, conformed dimensions | M2, M4, M5 | 2 | 2 | 4 | A5 | Wrong early choices cost a migration, not an outage. |
| 9 | Cost controls beyond a query | O8 | 2 | 2 | 4 | A2 | Budget surprises are common and bounded. |
| 10 | Recovery from bad writes | O7 | 3 | 1 | 3 | A4 | Rare, but without it a bad overwrite is permanent once time travel expires. |
| 11 | Retention, erasure, and retirement | G5, C4 | 3 | 1 | 3 | A3 (G5), A4 (C4) | Rare, legally sensitive. |
| 12 | Documentation of models and columns | G7 | 1 | 3 | 3 | A5 | Frequent but slow-burning. No incident follows directly. |
| 13 | Backfill procedure, schema drift rule, model versions | T2, I5, C2 | 2 | 1 | 2 | A1 (T2, I5), A4 (C2) | The principles exist. The missing parts are commands and templates. |

## Proposed next cards

Three stages. Each stage depends on the one before.

| stage | card | scope | done when |
| --- | --- | --- | --- |
| A. Fill the gaps | A1 ingest patterns | One skill for incremental strategy choice, `is_incremental()` filter with lookback, de-duplication to the latest row per key, CDC with deletes and ordering, the `on_schema_change` rule, and a bounded backfill procedure with a done-partitions log. Rows I1-I5, T2. | Each pattern runs on the DuckDB test project and, where the claim is BigQuery-specific, on BigQuery, the way #15 and #21 verified the current skills. |
| A | A2 operate in production | Extend quality-watch so its checks run on production on a schedule with an owner and a severity, plus a runbook template per pipeline, plus a retry and timeout policy. Adds a freshness SLO form (target, what counts as a miss, who is told), a freshness check on the real source, and cost guards that run on a schedule (custom quota, budget alert, storage and partition expiration). Rows O1-O5, O8, Q5, Q6, G8, R2, I6. | A synthetic pipeline that stops loading trips a check, and the runbook names the first step. |
| A | A3 access and data protection | One skill for field classification, least-privilege service accounts, row and column policies, masking, audit, retention and erasure. Rows R3, G1-G5. | Each policy is applied and read back on a sandbox dataset. |
| A | A4 environments and delivery | Dev, stg, prod targets; a CI workflow for a dbt project that runs `state:modified+` and the verify skill; deploy order for expand-then-contract run through dbt `versions` and `deprecation_date`; IaC and secrets pointers; recovery from a bad write; a retirement checklist. Rows D1-D5, O7, C2, C4. | The CI workflow runs on the test project, and a contract break fails it. |
| A | A5 modeling conventions | One skill for layer conventions (what staging, intermediate, and marts may do and read), a type 2 dimension with a dbt snapshot and its one-current-row test, choosing the partition column, granularity, and `require_partition_filter`, conformed dimensions shared across marts, and a minimum standard for model and column descriptions. Rows M2-M5, G7. | Each convention runs on the DuckDB test project (BigQuery for partition options), and `dbt docs generate` on the test project shows every model and column described. |
| B. One guided path | B1 guided path | One playbook from requirements to retirement with a gate per stage. Each gate is the matrix rows for that stage, as checks with evidence. Hide the Noise skills from the junior route. | Each gate cites the rows it enforces, and the generator checks that every row maps to a gate. Done in 0.12.0: eight gates hold all 53 rows, each cross-cutting row in the stage where it is first checked except G5, which sits in the deployment gate because retention and erasure must be settled before the first production deploy (the deploy, D3, is that gate's last check). C4 stays open until retirement. `tools/generate.mjs` checks the mapping. |
| C. Measure | C1 junior evaluation | Synthetic cases with planted defects (duplicate source rows, a late day, a PII column, an append that a retry doubles, a breaking rename, a source that stops). A junior-role agent on a weaker model runs each case through dstack. A grader scores against the matrix rows. | Scores before A, after A, and after B, with the transcripts kept as evidence. Done in `evals/junior/` (one haiku trial per cell, 6 cases x 3 refs): 32/41, 34/41, 31/41, a difference within noise. 7 of 18 sessions loaded any dstack skill, none opened the guided path or a Noise skill, and G1, C2, and T1 failed on every ref. `evals/junior/REPORT.md` lists the next candidates, each tied to a failing row. |

Ownership to avoid collisions: A1 to A5 each add their own skill directory and do not edit `de-mode/SKILL.md`. A2 alone edits `quality-watch`. B1 alone wires routing into `de-mode/SKILL.md` and owns the guided path playbook.

Decisions for the owner before stage B: whether hiding a Noise skill means a separate junior install, a `dstack-models.md` switch, or only leaving it out of the guided path playbook. The recommendation is the playbook-only option, because it changes no install and no skill. B1 took the playbook-only option: the Noise skills stay installed and reachable by slash command, and the guided path does not name them. If C1 shows a junior agent still loading them, a separate install is the next step to consider. C1 found no session loading a Noise skill, so the playbook-only option stays.
