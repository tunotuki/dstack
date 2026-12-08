### New model

**You own the grain, the definition, and the numbers. Plan, review, verify.** Delegate the SQL, stay in the lead. This playbook builds one new table or model. A whole new pipeline from request to retirement goes to **Junior path**.

1. Restate the goal and the smallest model that meets it. When the request leaves its decision, grain, freshness, or history unstated, run **requirements-grill** first and keep the spec it writes. When the model is for another team, turn the spec into an approved requirements document with **requirements-agreement** before the design.
2. Name the grain and the key of every table the model reads and the one it builds, with **principle-declare-the-grain**. Write what one row is. A metric the model computes, new or changed, goes through **definition-grill** before the SQL, so it is defined once (**principle-define-once**). A metric that already exists in another model goes to **Metric change**.
3. Settle the layer, folder, name, materialization, and partitioning with **modeling-conventions**. When two layouts are plausible, `architect` for both and pick on the numbers, not on taste.
4. Classify every column the model carries with **data-protection** section 1. A personal or sensitive column changes who may read the model, so settle that before the build.
5. Write the checks before the SQL with **test-first-data**: the contract on the columns readers rely on, `unique` and `not_null` on the key, `relationships` to its parents, and a unit test with fixed input rows for each piece of logic. Derive the expected rows from the requirement and run the checks to see them fail for the predicted reason.
6. Delegate the model to a subagent using your configured feature model. Scope it with the grain, the key, the checks, and the files. An incremental model also follows **ingest-patterns**: strategy, filter, latest row per key, and `on_schema_change: fail`.
7. Dry-run the model's SQL and read the bytes against the scan budget with **cost-check**. A scheduled model pays that scan on every run, so multiply before you accept it.
8. Build it into a development dataset and reconcile across the layer boundary (**principle-reconcile-the-count**): row counts, key uniqueness, and totals against the parent, quoted from the run. Run the repository's `verify-<pipeline>` skill when it has one. A pipeline with none gets **quality-watch** to generate it.
9. Run **sql-unslop** on the SQL, then spawn `dstack:sql-reviewer` on the `judgment and prose` model before review.
10. Name every reader the spec lists. Record each as a dbt exposure and prove the readers dbt does not see with **lineage-impact**. A model that replaces an older table follows **Schema change** for the move.
11. A model that will run on a schedule gets its owner, freshness promise, watch, and runbook from **pipeline-ops**, and its path to production from **data-delivery**. The first production build is a production write and waits for the user.
12. Run **Opening a PR**.

Patterns this playbook covers by name, from [`book-pattern-map.md`](../references/book-pattern-map.md): Full Loader and Incremental Loader (reload everything, or only what is new), Merger (upsert on a key), Horizontal Partitioner (split by date so queries read less), Constraints Enforcer (reject rows that break declared rules).

**Reply:** the grain and key, the definition's `METRICS.md` entry if there is one, the failing check before and the passing run after, the reconciliation numbers, the dry-run bytes, and what is left for production.
