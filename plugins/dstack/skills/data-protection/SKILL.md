---
name: data-protection
description: "Protect the data a pipeline holds: classify every field (public, internal, personal, sensitive) and give each class its handling, give each service account and reader the smallest role at the smallest scope with dbt grants, restrict rows with row access policies and columns with an authorized view, a keyed hash, policy tags, or masking, answer who read or changed a table, set retention, and erase one person from every layer, snapshot, and time-travel window. Use when a source has personal or sensitive fields, before granting a reader or a service account access, when a table needs row- or column-level restrictions, when someone asks who read a table, for an erasure or deletion request, or for /data-protection."
---

# Data protection

A leak is the largest incident a pipeline can cause, and it is a legal one as well as a technical one. This skill decides what each field is, who may read it, in which form, for how long, and how to remove one person when asked. **requirements-grill** asks at intake whether a source holds sensitive data; this skill answers what to do about it.

Behavior marked *measured* ran on dbt Core 1.12.7 with dbt-duckdb 1.11.1 in `tests/dbt/protect_scenarios.py`, on the synthetic project in `tests/fixtures/protect-shop/`, and the quoted output is what that run printed. BigQuery behavior is in [references/bigquery.md](references/bigquery.md), each statement marked with whether it ran on BigQuery.

Granting a role, creating or dropping a policy on a production table, changing a dataset's options, and deleting rows in production are production changes. Write them down for the user to apply. de-mode's Autonomy section pauses production writes and IAM changes; an erasure is both.

## 1. Classify every field

Give every column one class, in the source and in every model, and handle it by its class:

| class | what it is | handling |
| --- | --- | --- |
| public | figures already published, a product catalog | none |
| internal | business data that names no person: amounts, countries, timestamps, order ids | readers with access to the dataset |
| personal | anything that identifies a person alone or combined with other columns: name, email, phone, address, birth date, customer or device id, IP address | restricted layers only; a mart for a broad audience aggregates it away or drops it; an analysts' mart carries a keyed hash instead of the raw value (section 4); retention and erasure apply |
| sensitive | health, religion, ethnicity, sexual life, union membership, government ids, payment card numbers, credentials | do not load it unless a requirement names the use; if loaded, a separate dataset or a policy tag that only the named readers pass; only in `restricted` models, never in a mart for analysts or a broad audience |

Pseudonymous is not anonymous. A customer id, and a keyed hash of an email, still single out one person, so they stay personal. Aggregation removes a person only when no group is small; this skill does not check group sizes.

Write the class where the tools see it: `config: meta: {classification: personal}` on each column in the dbt YAML, and the readers of each model, snapshot, and seed as `config: meta: {audience: broad | analysts | restricted}`. A `broad` model may hold public and internal columns, an `analysts` model personal ones too, and only a `restricted` model sensitive ones. Sources count as restricted. Then run [`references/check_classification.py`](references/check_classification.py) after `dbt docs generate`:

```bash
dbt docs generate
python check_classification.py .
```

It compares the YAML (`target/manifest.json`) with the columns the warehouse built (`target/catalog.json`), and prints one line per finding: `UNCLASSIFIED`, `UNKNOWN_CLASS`, `EXPOSED` (a column whose class the model's audience may not see), `NO_AUDIENCE` and `UNKNOWN_AUDIENCE` (values are compared exactly, so `Broad` is unknown), `NOT_BUILT` (a declared column missing from the built table), and `NOT_IN_CATALOG` (a declared model, snapshot, seed, or source missing from the catalog, so its columns could not be checked; ephemeral models are skipped). It exits 0 with no finding, 1 with findings, and 2 when an artifact is missing or the catalog lists no node. It fails closed: a model that was never built, or a `dbt docs generate` run against an empty target, is a finding, not a pass. *Measured*:

- A column added in SQL with no YAML builds without complaint, and the manifest does not list it; the catalog does. The check printed `UNCLASSIFIED model.protect_shop.dim_customers.full_name` and exited 1.
- A personal column added to the broad mart and honestly classified printed `EXPOSED model.protect_shop.country_daily_sales.top_customer classification=personal audience=broad`.
- A column of the analysts' `dim_customers` classified sensitive printed `EXPOSED model.protect_shop.dim_customers.country classification=sensitive audience=analysts`; removing `fct_orders`' audience printed `NO_AUDIENCE`, and `audience: Broad` printed `UNKNOWN_AUDIENCE`.
- A model added without being built printed `NOT_IN_CATALOG model.protect_shop.unbuilt_mart`; a catalog emptied of nodes exited 2.

Run it wherever the build is checked before merge, so a new column cannot reach production unclassified.

## 2. Least privilege

Grant roles to groups and service accounts, never to individuals, on the smallest scope that works:

| principal | role | scope |
| --- | --- | --- |
| the pipeline's service account | BigQuery Job User | the project its jobs run in (Job User cannot be granted below a project) |
| | BigQuery Data Viewer | each source dataset |
| | BigQuery Data Editor, plus `bigquery.tables.setIamPolicy` if it applies dbt `grants` (a custom role; Data Owner also has it) | each dataset it writes; `bigquery.rowAccessPolicies.create`, `.update`, `.delete`, and `.setIamPolicy` too where it creates row access policies, and `.list` and `.get` to read them back (Data Owner has them) |
| the watch (**pipeline-ops**) | Job User and Data Viewer | the tables it checks, read-only |
| readers | Data Viewer | the mart dataset, or an authorized view's dataset; Job User where their queries run |
| people | no standing write to production | changes go through the pipeline |

Never give a pipeline project-level Data Editor, Data Owner, or Admin: it then reads and rewrites every dataset in the project. Create its datasets ahead of time, so it does not need `bigquery.datasets.create`.

Express table grants as dbt `grants`, so they are reviewed with the model and reapplied on every run:

```yaml
models:
  my_project:
    marts:
      +grants:
        roles/bigquery.dataViewer: ["group:analysts@example.com"]
```

Applying grants needs more than Data Editor. dbt-bigquery applies them with `GRANT` and `REVOKE` statements, which need `bigquery.tables.setIamPolicy` on a table or view and `bigquery.datasets.update` on a dataset ([DCL](https://cloud.google.com/bigquery/docs/reference/standard-sql/data-control-language)); Data Editor has neither, and Data Owner has both ([BigQuery roles](https://cloud.google.com/iam/docs/roles-permissions/bigquery)). Give the account that runs dbt a custom role, Data Editor's permissions plus `bigquery.tables.setIamPolicy`, on the datasets whose models carry `grants`, rather than Data Owner, which can also rewrite the dataset's own access list and delete it. Whoever can set a table's IAM policy can grant anyone any role on that table, so review `grants` changes like code changes. Not run: the sandbox account owned its datasets, so it had every permission; a Data Editor-only account was not tried.

dbt makes the grants on each node with a `grants` config match the config, revoking the rest; a node without one is left alone, and an empty list revokes every grantee of that role. On BigQuery it never sees, and so never revokes, a grant to the account that runs dbt (see [bigquery.md](references/bigquery.md)); keep the pipeline's own access out of `grants`. Read grants back with `INFORMATION_SCHEMA.OBJECT_PRIVILEGES` for tables and `bq show` for a dataset's access list.

## 3. Restrict rows

On BigQuery a row access policy filters a table's rows by who reads it:

```sql
create or replace row access policy region_jp
on `project.dataset.orders`
grant to ('group:sales-jp@example.com')
filter using (region = 'JP');
```

Rules that hold, all *measured* on BigQuery unless marked:

- **Everyone outside the grantee lists sees no row, and no error,** once a table has one policy, including the dataset owner who created it. A missing group reads an empty table and reports zeros.
- **The pipeline needs a `TRUE` filter.** An `UPDATE` or `DELETE` by a principal whose only policy filters rows fails with `User does not have full access for table ... due to row access policies`. Create a policy `filter using (true)` for the pipeline's service account first.
- **Replacing a table drops its policies.** `create or replace table` drops them, even when it selects from a table that has policies; `truncate table` keeps them. A dbt `table` model is replaced on every run, so its policies vanish on the second run unless a `post_hook` re-creates them. An incremental `merge` model keeps them on a normal run. A table's IAM bindings, unlike its policies, survive `create or replace`.

```sql
{{ config(materialized='table', post_hook=[
    "create or replace row access policy pipeline_all on {{ this }} grant to ('serviceAccount:pipeline@project.iam.gserviceaccount.com') filter using (true)",
    "create or replace row access policy region_jp on {{ this }} grant to ('group:sales-jp@example.com') filter using (region = 'JP')"
]) }}
```

- **A post-hook leaves a window, and fails open.** dbt-bigquery runs the `table` model's `create or replace table`, then the post-hooks, as separate statements (`macros/materializations/table.sql`). Between them the new table has no policy, so every principal with read access on the table or its dataset reads every row; if a post-hook fails, the run fails and the table stays that way until the next successful run. `--full-refresh` re-creates an incremental model with the same `create or replace table` (`incremental.sql`, the `full_refresh_mode` branch), so it drops that model's policies too, and the model has no post-hook to restore them unless you give it one. Not run on BigQuery; read from dbt-bigquery's source. Mitigations, strongest first:
  - Readers never read the policed table: they read an authorized view in another dataset (section 4), and the table's dataset grants them nothing. The window then only exposes rows to principals who already read the whole dataset.
  - Prefer an incremental `merge` model for a policed table, and set [`full_refresh: false`](https://docs.getdbt.com/reference/resource-configs/full_refresh) on it, so `--full-refresh` cannot replace it; rebuild it deliberately, with the policies re-created in the same change.
  - After every run, check that each policed table still has its policies (`<dataset>.INFORMATION_SCHEMA.ROW_ACCESS_POLICIES`, by `table_name`) and alert when one is missing; add it to **pipeline-ops**' post-run checks.
- Policy filters do not prune partitions, and a policy with a subquery bills its reads (documentation, not run).
- When the number of rows itself is secret, use separate tables; the documentation calls policies open to timing side channels.

## 4. Restrict and mask columns

In order of preference:

1. **Drop the column** from every model whose readers do not need it.
2. **A keyed hash for a join key.** Readers who join on a person but need not know who get `sha256(key || value)` with the key in a table only the pipeline reads. *Measured*: an unkeyed `sha256` of the emails was reversed for all 5 of 5 emails by hashing a list of 50 candidate addresses; the keyed tokens matched none of them, and with the key the same list matched all five. Keep the key out of SQL text: BigQuery keeps every query's text in `INFORMATION_SCHEMA.JOBS` for 180 days, readable by anyone with `bigquery.jobs.listAll`. The keyed token is still personal (section 1).
3. **An authorized view** in its own dataset that selects only the allowed columns or the keyed hash; readers get Data Viewer on the view's dataset and nothing on the source. Measured on BigQuery: authorizing the view and reading the access entry back.
4. **Policy tags and dynamic data masking** (column-level access control): a taxonomy of policy tags, Fine-Grained Reader for who sees the raw value, masking rules (SHA-256, nullify, default value, email mask, last four characters) for who sees a masked one. dbt sets a column's tag with `policy_tags` and needs `persist_docs: {columns: true}`. Not run: the sandbox account cannot create taxonomies or data policies.

## 5. Audit

Decide, and write in the runbook, what must be answerable, by whom, and for how long:

- **Who read or changed this table, from the projects you search,** for the last 180 days: [`references/table-access-log.sql`](references/table-access-log.sql) on `INFORMATION_SCHEMA.JOBS`. A read through a view is listed under the view's base tables, and a cached result is not listed. It counts query jobs only, so an export to Cloud Storage (an `EXTRACT` job, a real way out for data) and a `COPY` job are not listed, and a write through a partition decorator (`table$20261201`) is not matched as a write. Ran on BigQuery, in one project.
  It is not a complete answer. `INFORMATION_SCHEMA.JOBS` holds only the jobs run in the project you query it in, in one region, so a reader that runs its queries from another project (a BI tool, another team, a scheduled query elsewhere) is missing (the same limit as in **lineage-impact**, step 3). Reads that make no query job are missing too: the BigQuery Storage Read API (Spark, Dataflow, pandas and BI connectors read tables this way), `tabledata.list`, and the console's table preview. To widen it, run the query in every project that may read the table; or, with `bigquery.jobs.listAll` on the organization, against `INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION`, which covers the organization's projects but not projects in other organizations and has no `query` column. For a complete answer use the Data Access audit logs below: they record each read of the table whichever project ran it: query reads as `TableDataRead` events on the dataset, and Storage Read API v1 `ReadRows` calls on the table (the older v1beta1 and v1beta2 `ReadRows` write no audit log). Report which projects and region you searched. The organization view and the audit logs were not run.

- **Every reader, beyond 180 days, or reads outside BigQuery jobs:** Cloud Audit Logs. BigQuery's Data Access logs are on by default and cannot be turned off; the `_Default` bucket keeps them 30 days, so route them to a bucket or sink with the retention the audit requirement names (documentation, not run).
- **Which policies exist now:** `INFORMATION_SCHEMA.ROW_ACCESS_POLICIES` and `OBJECT_PRIVILEGES`. Policy creation and deletion are audit-logged without their filter.

## 6. Retention

Write each table's retention as a decision (**data-modeling-docs**, the retention line of a decision record), then enforce it: `partition_expiration_days` on event tables, `expiration_timestamp` on one-off tables, a dataset default for scratch datasets. **pipeline-ops** has the commands and what they did on BigQuery.

Deleted rows outlive the delete. BigQuery keeps them readable through time travel for the dataset's window, 7 days by default and 2 days at the least (`max_time_travel_hours = 48`), and then 7 more days in fail-safe, which only Google support can read. Set the window when the dataset is created: a change is refused within an hour of the last one, and creating the dataset counts.

## 7. Erase one person

1. **Inventory every table that holds the person's key**: the sources, every model downstream (`dbt ls --select source:<source>+`, and **lineage-impact** for readers outside dbt), every snapshot, and copies outside dbt: exports, extracts, scratch datasets, table snapshots and clones.
2. **Tell the source's owner.** *Measured*: after the person was erased, the next delivery brought one of the person's orders back into `raw.orders` and the incremental model. Until the source stops sending the key, every load undoes the erasure.
3. **Delete from the sources, then by key from every persisted model.** Table models and views drop the rows on the next build, but incremental models and snapshots keep them. *Measured*: after the source rows were deleted and the project rebuilt, the incremental `fct_orders` still held 2 of the person's orders and the snapshot both versions of the customer; deleting by key removed those 2 orders from `fct_orders` and both versions from the snapshot. On a copy of the same warehouse, `--full-refresh` cleared the incremental model and left both snapshot rows. Delete from snapshots by key; `--full-refresh` never rebuilds them. Prefer the delete by key on incremental models too: on BigQuery a full refresh also drops the model's row access policies (section 3).
4. **Prove it** with [`references/erasure-proof.sql`](references/erasure-proof.sql): one row per table, `ok` 1 when nothing remains. Run it again after the next scheduled run. On a table with row access policies, run it as a principal that sees every row, or the proof is false: a principal outside the policies reads 0 rows with no error (section 3), so `ok` is 1 while the person's rows are still there. Before the proof, list each table's policies (`bq ls --row_access_policies <dataset>.<table>` shows filters and grantees; `<dataset>.INFORMATION_SCHEMA.ROW_ACCESS_POLICIES` shows filters only) and check that one with `filter_predicate` `TRUE` names the principal running the proof, or a group it belongs to; a table with no policy needs nothing. On BigQuery the proof ran after a `DELETE` and showed the table clear; it was not run on a table with row access policies. *Measured*: after deleting by key from `fct_orders` and the snapshot, every table returned `ok` 1, and stayed so after the next load and build.
5. **Count time travel and copies.** The deleted rows stay readable through time travel and in any table snapshot taken before the delete (measured on BigQuery). The erasure is complete when the window and fail-safe have passed: the delete time plus `max_time_travel_hours` plus 7 days. Delete the table snapshots and clones that hold the person, or record when they expire.
6. **Log the request** with its id, the date, the tables, and the proof's result. Keep the person's data out of the log.

## 8. Hand over

The pipeline's data is protected when:

- [ ] every column, in sources and models, has a class, and `check_classification.py` exits 0 where the build is checked;
- [ ] each service account and reader group has the roles in section 2 and no more, written as dbt `grants` or in infrastructure code;
- [ ] each row or column restriction is applied and read back, and table models re-create their policies in a post-hook;
- [ ] the audit questions, who answers them, and the log retention are written in the runbook;
- [ ] each table has a retention decision and the expiration that enforces it;
- [ ] the erasure inventory for each personal key is written, with the proof query filled in.

A policy that was never read back is a draft.
