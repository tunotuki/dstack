# data-protection on BigQuery

Each statement is marked **ran** when it was run on BigQuery in a personal sandbox project, on synthetic data, with BigQuery CLI 2.1.42, dbt-core 1.12.7, and dbt-bigquery 1.12.4, every query capped by `maximum_bytes_billed` (2026-12-05, UTC), and **not run** when it comes from the documentation or dbt-bigquery's source only. The account that ran it held a custom role with job creation, job listing, and dataset creation on the project, and owned only the datasets it created; a second principal was named by its workload identity pool (`principalSet://iam.googleapis.com/projects/<number>/locations/global/workloadIdentityPools/<pool>/*`), used only as a grantee.

## Row access policies

- **ran** A principal in a policy's grantee list reads only the rows its filter allows (3 of 6), even as the dataset owner. The job's statistics carry `rowLevelSecurityStatistics.rowLevelSecurityApplied: true`. `<dataset>.INFORMATION_SCHEMA.ROW_ACCESS_POLICIES` returns the policy's name and `filter_predicate`, and `bq ls --row_access_policies <dataset>.<table>` returns it with its grantees.
- **ran** After the only policy was replaced by one for another principal, the dataset owner that created both read 0 rows, with no error.
- **ran** `UPDATE` and `DELETE` by a principal whose only policy filters rows fail: `User does not have full access for table '<table>' due to row access policies.` (error reason `invalidQuery`). With a second policy `FILTER USING (TRUE)` for the same principal, the `UPDATE` changed all 6 rows. The documentation adds that a `MERGE` needs the `TRUE` filter on its target and acts only on the visible rows of a source that has policies ([row-level security with other features](https://cloud.google.com/bigquery/docs/using-row-level-security-with-features)); not run.
- **ran** `TRUNCATE TABLE` keeps the policies. `CREATE OR REPLACE TABLE ... AS SELECT * FROM <a table with policies>` leaves the new table with none.
- **ran** dbt-bigquery: on a second `dbt run`, a `table` model lost a policy created after the first run; a `table` model whose `post_hook` runs `create or replace row access policy ... on {{ this }}` had it again; an incremental `merge` model kept its policy and appended 2 rows (6 to 8) under a `TRUE` filter for the account running dbt. The `table` materialization runs `create or replace table` (`dbt-bigquery/src/dbt/include/bigquery/macros/adapters.sql`).
- **ran** A policy granted to `domain:example.com` is refused: `IAM setPolicy failed for RowAccessPolicy ...: Domain example.com does not exist.` A grantee must exist.
- **not run** Policy filters do not take part in partition pruning, and a policy with a subquery bills the tables it reads ([introduction](https://cloud.google.com/bigquery/docs/row-level-security-intro#pricing)). Only a table administrator can read the history (time travel) of a table that has or had policies ([features](https://cloud.google.com/bigquery/docs/using-row-level-security-with-features)).

## Grants and least privilege

- **ran** `GRANT \`roles/bigquery.dataViewer\` ON TABLE <table> TO '<principal>'` binds the role on one table, and `` `region-us`.INFORMATION_SCHEMA.OBJECT_PRIVILEGES `` with `object_schema` and `object_name` reads it back. The binding was still there after `CREATE OR REPLACE TABLE`; row access policies are not.
- **ran** dbt `grants: {roles/bigquery.dataViewer: [<principal>]}` on a `table` model granted the role on the table, and changing the list to `[]` revoked it on the next run.
- **ran** A grant in dbt `grants` to the account that runs dbt is made but never revoked: after the list was emptied, the binding was still there and dbt reported success. dbt-bigquery reads the current grants with `split(grantee, ':')[offset(1)] != session_user()` (`dbt-bigquery/src/dbt/include/bigquery/macros/adapters/apply_grants.sql`), so it never sees its own.
- **not run** BigQuery Job User can be granted only on a project, folder, or organization; Data Viewer and Data Editor down to a dataset, table, or view ([access control](https://cloud.google.com/bigquery/docs/access-control)). `OBJECT_PRIVILEGES` is in Preview and lists only bindings set directly on the object ([OBJECT_PRIVILEGES](https://cloud.google.com/bigquery/docs/information-schema-object-privileges)).

## Columns

- **ran** An authorized view: adding `{"view": {"projectId", "datasetId", "tableId"}}` to the source dataset's `access` list with `bq update --source <file> <project>:<dataset>` succeeded, `bq show` returned the entry, and the view, in its own dataset, returned `to_hex(sha256(concat(<key>, email)))`, 64 hex characters, in place of each email. That a reader with Data Viewer on the view's dataset only can query the view and not the source was not run (one principal could query).
- **not run** Column-level access control: a taxonomy and policy tags need Policy Tag Admin (`datacatalog.taxonomies.create`); a reader needs Fine-Grained Reader (`datacatalog.categories.fineGrainedGet`) for a tagged column, `SELECT *` without it fails and lists the columns, and `SELECT * EXCEPT (<column>)` works ([column-level security](https://cloud.google.com/bigquery/docs/column-level-security)).
- **not run** Dynamic data masking: data policies on policy tags or directly on columns, masking rules custom routine, random hash (column data policies only), SHA-256, email mask, last four, first four, date year, default value, nullify, in that priority; Masked Reader (`bigquerydatapolicy.maskedReader`); needs the BigQuery Data Policy API, and the Enterprise or Enterprise Plus edition, or on-demand pricing ([data masking](https://cloud.google.com/bigquery/docs/column-data-masking-intro)).
- **not run** dbt-bigquery sets a column's policy tag from `policy_tags:` on the column, and only with `persist_docs: {columns: true}` ([BigQuery configurations](https://docs.getdbt.com/reference/resource-configs/bigquery-configs)).

## Audit

- **ran** [`table-access-log.sql`](table-access-log.sql) listed, for one table, the running account's `CREATE_TABLE_AS_SELECT` as a write, and its `SELECT`s and a `CREATE_VIEW` over the table as reads. A query on a view lists the view's base tables in `referenced_tables`, so reads through a view count as reads of its base tables.
- **ran** The query text of every job is in `INFORMATION_SCHEMA.JOBS`; the harness reads its own job ids and statements there. The view keeps 180 days and needs `bigquery.jobs.listAll` ([JOBS view](https://cloud.google.com/bigquery/docs/information-schema-jobs)). `referenced_tables` is empty for cache hits (documentation; not run).
- **not run** BigQuery Data Access audit logs are on by default and cannot be disabled; the `_Default` log bucket keeps 30 days, `_Required` 400 days; reading Data Access logs needs `roles/logging.privateLogViewer` ([audit logs](https://cloud.google.com/bigquery/docs/introduction-audit-workloads), [Logging quotas](https://cloud.google.com/logging/quotas)). The harness has no Logging role.

## Retention and erasure

- **ran** A dataset's time-travel window can change once an hour, and creating the dataset counts: `ALTER SCHEMA ... SET OPTIONS (max_time_travel_hours = 48)` minutes after `bq mk` failed with `dataset time travel window can only be modified once in 1 hours`.
- **ran** `CREATE SCHEMA ... OPTIONS (max_time_travel_hours = 48)` set the shortest window, and `` `region-us`.INFORMATION_SCHEMA.SCHEMATA_OPTIONS `` read back 48; 24 was refused.
- **ran** After `DELETE` of one person's row, [`erasure-proof.sql`](erasure-proof.sql) showed the table clear (`ok` 1) and a table snapshot taken before the delete still holding the row (`ok` 0), and `FOR SYSTEM_TIME AS OF` a time before the delete still returned it.
- **not run** After the window, deleted data stays 7 more days in fail-safe, which users cannot query and which needs Cloud Customer Care to recover ([time travel](https://cloud.google.com/bigquery/docs/time-travel)).
