### Junior path

One route for building a pipeline from the request to its retirement, for someone new to data engineering or to dstack. It has eight gates, one per stage. Each gate is a list of checks, and each check carries the id of the row it enforces in the [coverage matrix](https://github.com/tunotuki/dstack/blob/main/docs/coverage-matrix.md). Every row of the matrix is in exactly one gate, and `tools/generate.mjs` fails the build when one is missing, repeated, or unknown.

**How to pass a gate.** Copy the gates and their checks into the todolist. A check passes when its evidence is quoted from a real run or a real file: command output, a query's rows, a file path and the lines that matter. A check that does not apply passes with `n/a: <fact>`, where the fact is one you found, such as "the spec's History line says no backfill". A check without evidence keeps its gate open, and the next stage does not start. Passing a check never lifts a pause from de-mode's Autonomy section: writes to production, `terraform apply`, IAM changes, the real run of a backfill, and deploys still wait for the user.

**Skills on this path.** Each check names the skill that does the work. Those skills, the principle skills the checks name, and the skills de-mode's Non-negotiables route to are the whole path. Do not load another skill for this work. The playbooks this path uses are Opening a PR, Babysit, Session pickup, and Pause safely.

**Partial rows.** Three rows are only partly covered by dstack (I5, D4, O1). Their checks say what is missing. Do what the check asks, and list the missing part as open in the hand-over, so nobody reads the gate as complete.

1. **Requirements gate.** Rows R1, R2, R3, R4, R5, R6.
   - **R1.** Run the **requirements-grill** skill until the requester confirms the spec. Evidence: the spec block with every line filled, and the requester's confirmation.
   - **R2.** Fill the freshness promise in the **pipeline-ops** skill's section 2 from the spec's Freshness line: the load column it is measured on, the threshold, what counts as a miss, the objective, and who is told (**principle-state-the-freshness**). Evidence: the filled form.
   - **R3.** Name every personal or sensitive field the sources carry and its handling, per the **data-protection** skill's section 1. Evidence: the spec's Sensitive data line, or `n/a: <the sources and columns you read>` when there is none.
   - **R4.** Every metric the spec names is in `METRICS.md`, or is settled by the **definition-grill** skill before the SQL (**principle-define-once**). Evidence: the `METRICS.md` section for each metric, naming the one model that implements it.
   - **R5.** Every business term the spec uses is in the glossary, per the **data-modeling-docs** skill. Evidence: the glossary entry for each term.
   - **R6.** Agree a scan budget before building, per the **cost-check** skill's "Before the run" (**principle-price-the-scan**). Evidence: the spec's Cost line with the schedule and the budget.
2. **Modeling gate.** Rows M1, M2, M3, M4, M5, M6, G1, G7.
   - **M1.** Name the grain and the key of every model and guard the key with a test (**principle-declare-the-grain**). Evidence: the grain sentence in each model's description and its key test in the YAML.
   - **M2.** Put every model in its layer, per the **modeling-conventions** skill's section 1. Evidence: `check_conventions.py` output with no `LAYER`, `NO_LAYER`, or `NAMING` line, after `dbt docs generate`.
   - **M3.** Choose the history from the spec's History line: a type 2 dimension from a snapshot, or a restated table, per the **modeling-conventions** skill's section 2. Evidence: the decision, and for type 2, `scd2-checks.sql` returning no row.
   - **M4.** For a large BigQuery table, choose the partition column, granularity, clustering, and `require_partition_filter`, per the **modeling-conventions** skill's section 3. Evidence: the `partition-profile.sql` rows and the choice, or `n/a: <warehouse, or table size>`.
   - **M5.** Each entity has one conformed dimension that every mart joins, per the **modeling-conventions** skill's section 4. Evidence: `check_conventions.py` output with no `BYPASSES_DIMENSION`, `NO_ENTITY`, or `ENTITY_NOT_UPSTREAM` line, and a `relationships` test on each fact's key.
   - **M6.** Ask the **architect** skill for two layouts, and record each hard-to-reverse choice (partition column, history type, a departure from the layers) as a decision, per the **data-modeling-docs** skill. Evidence: the decision records.
   - **G1.** Give each personal or sensitive column its handling (drop, aggregate, keyed hash, or restrict) and write `meta.classification` and `meta.audience`, per the **data-protection** skill's sections 1 and 4. Evidence: `check_classification.py` exiting 0 on the built development models.
   - **G7.** Describe every model and column, grain first, per the **modeling-conventions** skill's section 5. Evidence: `check_conventions.py` output with no `UNDESCRIBED_MODEL`, `NO_GRAIN`, or `UNDESCRIBED_COLUMN` line.
3. **Ingestion gate.** Rows I1, I2, I3, I4, I5, I6.
   - **I1.** Write down the five source facts, then pick the strategy and the filter, per the **ingest-patterns** skill. Compare an incremental build with a rebuild using the **sql-unslop** skill's `same-result.sql`. Evidence: the five facts, the strategy, and the same-result row.
   - **I2.** Filter on the load time with a lookback, and look for the rows a load missed, per the **ingest-patterns** skill. Evidence: the `compare-periods.sql` rows after a late day was loaded.
   - **I3.** Keep the latest row per key, per the **ingest-patterns** skill. Evidence: the key test passing after a re-sent file.
   - **I4.** Apply a change feed in sequence order, dropping stale changes and applying deletes, per the **ingest-patterns** skill. Evidence: a run with a stale change and a delete, or `n/a: <the source sends full rows and no deletes>`.
   - **I5.** Set `on_schema_change` on every incremental model, per the **ingest-patterns** skill, and treat the source's columns as a promise (**principle-contract-the-schema**). Partial in dstack: there is no contract artifact agreed with the producer. Evidence: the `on_schema_change` value per model and the source owner from the spec, with the producer contract listed as open.
   - **I6.** Give every source a freshness threshold, per the **pipeline-ops** skill's section 3. Evidence: `dbt source freshness` output for each source.
4. **Transformation gate.** Rows T1, T2, T3, T4.
   - **T1.** Every write merges on a key or replaces a partition (**principle-rerun-safely**). Evidence: the row count and key total after two runs of the same period, equal.
   - **T2.** Recompute history only as a backfill, per the **ingest-patterns** skill's "Backfill" (**principle-backfill-on-purpose**). The real run waits for the user. Evidence: the window, the dry-run bytes, one checked period, and the done-partitions log, or `n/a: <the spec's History line>`.
   - **T3.** Know the grain on both sides of every join, and fix a fan-out at the join key, never with `DISTINCT` (**principle-declare-the-grain**). Before review, run `dstack:sql-reviewer`. Evidence: each join's output row count against its grain table's, and the reviewer's report.
   - **T4.** Run the **sql-unslop** skill over every SQL file you wrote. Evidence: the same-result row for each rewritten model.
5. **Testing gate.** Rows Q1, Q2, Q3, Q4, Q5, Q6.
   - **Q1.** Write the failing check before the model logic, per the **test-first-data** skill. Evidence: the failure quoted before the change and the passing run after.
   - **Q2.** Test keys and relationships, per the **test-first-data** skill. Evidence: the `dbt test` output listing the `unique`, `not_null`, and `relationships` tests passing.
   - **Q3.** Reconcile counts and totals across each layer boundary (**principle-reconcile-the-count**), with the `verify-<pipeline>` skill the **quality-watch** skill generates. Evidence: its check rows from a development run.
   - **Q4.** Enforce a contract on every model another team or tool reads, and diff the built schema with the **schema-diff** skill. Evidence: the enforced contract in the YAML and the schema-diff output.
   - **Q5.** Add the volume and accepted-range checks, per the **quality-watch** skill's section 8. Evidence: each check's row from a run, and a planted short day that failed the volume check.
   - **Q6.** Give every test a severity and a route, per the **pipeline-ops** skill's section 4. Evidence: the severity per test in the YAML and the route of each.
6. **Deployment gate.** Rows D1, D2, D3, D4, D5, G2, G3, C1, C2, C3, G6.
   - **D1.** Separate dev, ci, and prod by credentials, per the **data-delivery** skill's section 1. Evidence: `dbt ls` output per target showing different schemas, and the one principal that can write production.
   - **D2.** Run CI on every pull request with the **data-delivery** skill's `dbt-ci.yml`. Evidence: a CI run that failed on a planted contract break, and one that passed.
   - **D3.** Deploy after the merge and rehearse a revert, per the **data-delivery** skill's section 4. Deploys wait for the user. Evidence: the deploy run and the rehearsed revert.
   - **D4.** Put datasets, service accounts, roles, and the state bucket in infrastructure code, starting from the **data-delivery** skill's `iac.tf`. Partial in dstack: the template is validated, never applied, and schedulers, scheduled queries, and alert routes are not templated. `terraform apply` waits for the user. Evidence: `terraform validate` and `terraform plan` output, with what is not in code listed as open.
   - **D5.** Keep keys out of the repository, per the **data-delivery** skill's section 2. Evidence: the search for keys and its empty result, and the credential fields in `profiles.yml`.
   - **G2.** Give each service account and reader group the smallest role at the smallest scope as dbt `grants`, per the **data-protection** skill's section 2. IAM changes wait for the user. Evidence: the grants in the YAML and the roles read back after they were applied.
   - **G3.** Apply each row or column restriction G1 calls for and read it back, per the **data-protection** skill's sections 3 and 4. Evidence: a query as a principal that may see the rows and one as a principal that may not, or `n/a: <G1's handling needs no restriction>`.
   - **C1.** For a change to a table others read, expand then contract (**principle-expand-then-contract**), diff it with the **schema-diff** skill, and find every reader with the **lineage-impact** skill. Evidence: the schema-diff classes and the reader list, or `n/a: <only new tables>`.
   - **C2.** Ship a breaking change through model versions with a deprecation date, per the **data-delivery** skill's section 5. Evidence: the `versions` block, the deprecation date, and the reader list, or `n/a: <no contract broken>`.
   - **C3.** A metric definition another team reads changes only through the **definition-grill** skill, and the change waits for the user. Evidence: the `METRICS.md` change and the rows that differ, or `n/a: <no shared metric changed>`.
   - **G6.** Record every reader the spec's Delivery line names as a dbt exposure, and prove the readers beyond dbt with the **lineage-impact** skill. Evidence: the exposures and the reader query's rows.
7. **Operations gate.** Rows O1, O2, O3, O4, O5, O6, O7, O8, G4, G8.
   - **O1.** Order the schedule by data (loader, freshness gate, build, watch), per the **pipeline-ops** skill's section 6. Partial in dstack: no DAG, sensor, or DAG test is templated. Evidence: the written schedule and a run where a stale source stopped the build, with the DAG listed as open.
   - **O2.** Give every scheduled task a retry count, a backoff, and a timeout that fit inside the freshness threshold, per the **pipeline-ops** skill's section 6. Evidence: the numbers per task and their sum against the threshold.
   - **O3.** Run the production watch once, per the **pipeline-ops** skill's section 3 and the **quality-watch** skill's section 8. Evidence: the watch's output and exit code 0.
   - **O4.** Give every alert an owner, a route, and a runbook section, per the **pipeline-ops** skill's section 4. Evidence: the alert lines in `watch.yml`.
   - **O5.** Write the runbook, per the **pipeline-ops** skill's section 5, and run every first step once. Evidence: the runbook's path and each first step's output.
   - **O6.** The runbook sends a wrong, late, or missing number to the **incident-triage** skill before anyone changes SQL. Evidence: the runbook lines that say so.
   - **O7.** Write how each table is recovered from a bad write inside its time-travel window, per the **data-delivery** skill's section 7. Evidence: the runbook's recovery line per table.
   - **O8.** Set the cost guards, or list them with who must set them, per the **pipeline-ops** skill's section 7. Evidence: the guards and the `bytes-billed-today.sql` rows.
   - **G4.** Write the audit questions, who answers them, and the log retention in the runbook, per the **data-protection** skill's section 5. Evidence: the runbook section and one run of `table-access-log.sql`.
   - **G8.** Name one owner in dbt, `watch.yml`, and the runbook, per the **pipeline-ops** skill's section 1. Evidence: the three places, naming the same owner.
8. **Retention and retirement gate.** Rows G5, C4. Pass G5 before the first production deploy, and C4 when the table or pipeline is retired.
   - **G5.** Decide each table's retention and set the expiration, and write the erasure inventory for each personal key, per the **data-protection** skill's sections 6 and 7. Evidence: the expiration read back, and the inventory with `erasure-proof.sql` filled in, or `n/a: <R3 found no personal data>` for the inventory.
   - **C4.** Retire a table or pipeline with the **data-delivery** skill's checklist in section 8. Evidence: the checklist and the `orphans.sql` output with every row explained.

**Hand-over.** Reply with each gate, its checks, and their evidence or `n/a` fact, and the open items from the partial rows.
