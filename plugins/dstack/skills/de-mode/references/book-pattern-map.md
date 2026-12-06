# Book pattern map

A lookup from the patterns of *Data Engineering Design Patterns* (Bartosz Konieczny; Japanese edition *データエンジニアリングデザインパターン*, O'Reilly Japan) to the dstack skills and principles that cover them. Use it at design time. Name the problem with the book's pattern name, find its row, and open the skill in the third column.

The table lists 70 patterns in 9 chapters (chapters 2 to 10). Coverage: **22 Covered, 31 Partial, 17 None.**

## How to read it

- **Pattern.** The English name and the Japanese name, as in the publisher's [table of contents](https://www.oreilly.co.jp/books/9784814401857/). The two patterns named Vertical Partitioner (chapters 7 and 8) are different patterns and have separate rows.
- **Problem.** One line in dstack's own words. It is a pointer to the book's chapter, not a summary of it, and it quotes nothing from the book.
- **dstack skill or principle.** The skill and the section that handle the problem, linked. "Nothing" means no skill text addresses it. A closest-neighbour note may follow.
- **Status.**
  - **Covered** (カバー済み): a skill says what to do and how to check it.
  - **Partial** (一部): the concern is named, but a step, a check, a template, or the whole mechanism is missing. The last column says which.
  - **None** (無し): no skill text addresses it.
- **Notes.** What limits the claim, from the skill's own text: what ran and what was written from documentation.

## What was checked

- Every dstack side of a row was read from the skill's `SKILL.md` body on `main` at the commit this file was written, not from the skill's name. The notes repeat the limits those skills state about themselves (measured on DuckDB, ran on BigQuery, or written from documentation).
- The book side is unverified. The pattern names and their grouping come from the publisher's table of contents. The one-line problems are written from the pattern names and section headings, without reading the book's text, so a problem line can differ from the book's own framing. Read the book's section before relying on a row marked Partial or None.
- A None row is an absence in dstack, not a judgment that the pattern matters. Whether to fill it belongs to a separate issue.

## Chapter 2. Data ingestion (取り込み)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Full Loader (フルローダ) | Reload the whole dataset on every run. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Before writing the model": rebuild as a `table` when the rebuild fits the cost and time budget; [principle-rerun-safely](../../principle-rerun-safely/SKILL.md). | Covered | The decision rule and the rebuild-equals-incremental check are written. Extracting from a source system is out of scope (dbt only). |
| Incremental Loader (インクリメンタルローダ) | Load only what is new since the last run. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Pick the strategy", [ingest-patterns](../../ingest-patterns/SKILL.md) "Write the filter" (load column, lookback, `>=` with a key). | Covered | Measured on dbt-duckdb; BigQuery statements come from documentation. |
| CDC (Change Data Capture) (CDC（変更データキャプチャ）) | Apply a source's feed of inserts, updates, and deletes in commit order. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Apply a change feed" (order by sequence, drop stale changes, tombstones for deletes). | Covered | Consuming the feed is covered. Turning on log-based capture at the source database is not. |
| Passthrough Replicator (パススルー複製) | Copy a dataset to another place unchanged. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Find the rows a load missed" (`compare-periods.sql` on source and target); [principle-reconcile-the-count](../../principle-reconcile-the-count/SKILL.md). | Partial | Only the check that a copy matches its source. No skill says how to build or schedule the copy. |
| Transformation Replicator (変換複製) | Copy a dataset while changing it in flight (drop or mask fields, reshape). | [data-protection](../../data-protection/SKILL.md) "1. Classify every field" and [data-protection](../../data-protection/SKILL.md) "4. Restrict and mask columns" (drop, keyed hash); [modeling-conventions](../../modeling-conventions/SKILL.md) "1. Layers" (staging does rename and cast). | Partial | The per-field rules for what to remove or mask are written. The replication mechanism is not. |
| Compactor (コンパクタ) | Merge many small files or partitions into fewer large ones. | Nothing. Closest text: [modeling-conventions](../../modeling-conventions/SKILL.md) "3. Partition and cluster a BigQuery table" warns that small partitions add metadata and suggests clustering. | None | No compaction or small-file guidance in any skill. |
| Readiness Marker (準備マーカ) | A consumer starts only after the producer marks the dataset complete. | [pipeline-ops](../../pipeline-ops/SKILL.md) "3. Watch production": `dbt source freshness` as the gate before the build. | Partial | The gate measures the age of the newest load, not an explicit completeness marker, so a partial load can pass it. |
| External Trigger (外部トリガ) | Start a run when an outside event arrives, not on a clock. | [pipeline-ops](../../pipeline-ops/SKILL.md) "6. Retries and timeouts": order the run by data (loader, gate, build, watch), each step starting after the one before succeeded. | Partial | The ordering rule is written. No sensor, event subscription, or DAG was written or run (coverage matrix row O1). |

## Chapter 3. Error management (エラー管理)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Dead-Letter (デッドレター) | Route records that cannot be processed to a side store instead of failing or dropping them. | Nothing. The skills fail loudly at the boundary ([principle-contract-the-schema](../../principle-contract-the-schema/SKILL.md), [pipeline-ops](../../pipeline-ops/SKILL.md) "4. Severity and routing" `block`) and do not route bad input records to a side store. | None | dbt `store_failures` keeps failing test rows ([pipeline-ops](../../pipeline-ops/SKILL.md) section 4), but that stores test findings, not rejected input records. |
| Windowed Deduplicator (ウィンドウ内重複排除) | Drop repeated records of the same key that arrive within a time window. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Keep the latest row per key" (rank the batch by the order column, check against the stored row). | Covered | Batch de-duplication is covered. A streaming state window with expiry is not. |
| Late Data Detector (遅延データ検出) | Recognize a record that arrived after its period was already processed. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Before writing the model" (the lateness fact); [ingest-patterns](../../ingest-patterns/SKILL.md) "Find the rows a load missed"; [pipeline-ops](../../pipeline-ops/SKILL.md) "3. Watch production" (age of the newest load). | Partial | Lateness is measured after the fact. Nothing flags a late record as it arrives. |
| Static Late Data Integrator (静的遅延データ統合) | Reprocess a fixed trailing window on every run so late records land. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Write the filter" (lookback at least as long as the lateness); [principle-state-the-freshness](../../principle-state-the-freshness/SKILL.md). | Covered | Measured: a row inside the lookback landed, a row older than it was missed until a backfill. |
| Dynamic Late Data Integrator (動的遅延データ統合) | Reprocess only the periods that actually received late records. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Write the filter" (filter on the load column) and [ingest-patterns](../../ingest-patterns/SKILL.md) "Backfill" (failing periods from `compare-periods.sql` become the window). | Partial | The loader reads late rows by load time. Rebuilding the affected downstream periods is a manual backfill, not automatic. |
| Filter Interceptor (フィルタ傍受) | Count and expose what a filter removes, so silent loss shows up. | [principle-reconcile-the-count](../../principle-reconcile-the-count/SKILL.md) (explain every difference: filtered rows, late data, dedupe); [quality-watch](../../quality-watch/SKILL.md) "3. Write the checks" (`reconcile.sql`). | Partial | The reconciliation catches a filter's effect between layers. Nothing instruments the filter itself. |
| Checkpointer (チェックポインタ) | Record progress so a failed job resumes where it stopped. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Backfill" (done-partitions log); [pipeline-ops](../../pipeline-ops/SKILL.md) "6. Retries and timeouts" (`dbt retry` reruns only failed and skipped nodes). | Partial | Batch-level resume only. Offsets and state for a streaming job are not covered. |

## Chapter 4. Idempotency (冪等性)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Fast Metadata Cleaner (高速メタデータクリーナ) | Clear old data with a metadata-only operation (truncate, drop partition) before a rewrite. | [principle-rerun-safely](../../principle-rerun-safely/SKILL.md) (replace a partition); [ingest-patterns](../../ingest-patterns/SKILL.md) "Pick the strategy" (`insert_overwrite`). | Partial | Partition replacement is covered. Choosing a metadata operation over a row delete for speed is not discussed. |
| Data Overwrite (データ上書き) | Replace a whole partition or table so a rerun yields the same rows. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Pick the strategy" (`microbatch`, `insert_overwrite`); [principle-rerun-safely](../../principle-rerun-safely/SKILL.md). | Covered | Measured: `--event-time-start` and `--event-time-end` ran exactly the batch for one period. |
| Merger (マージ) | Upsert records on a key so a rerun updates instead of duplicating. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Pick the strategy" (`merge` with `unique_key`); [ingest-patterns](../../ingest-patterns/SKILL.md) "Keep the latest row per key". | Covered | Includes the batch-duplicate trap: `merge` resolves a key against the target, not inside the batch. |
| Stateful Merger (ステートフルマージ) | Merge while consulting stored state to decide which incoming version still applies. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Keep the latest row per key" rule 2 and [ingest-patterns](../../ingest-patterns/SKILL.md) "Apply a change feed" (join the batch to `{{ this }}`, keep a row only if its sequence is newer). | Partial | The stored-row comparison and tombstones are written. A separate state table is not. |
| Keyed Idempotency (キーによる冪等) | Derive a deterministic key per record so a repeated write hits the same row. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Before writing the model" (the key fact), [principle-declare-the-grain](../../principle-declare-the-grain/SKILL.md), [principle-rerun-safely](../../principle-rerun-safely/SKILL.md). | Partial | Keys come from the source. Generating a deterministic key for data that has none is not covered. |
| Transactional Writer (トランザクションライタ) | Make a multi-step write all-or-nothing. | [principle-rerun-safely](../../principle-rerun-safely/SKILL.md) (delete plus insert needs one transaction or a swap); [principle-make-operations-idempotent](../../principle-make-operations-idempotent/SKILL.md) (write aside, then rename into place). | Partial | Stated as principle only. No warehouse transaction or swap procedure is given. |
| Proxy (プロキシ) | Readers use a stable view that points at the current immutable version of a dataset. | [data-delivery](../../data-delivery/SKILL.md) "5. Break a contract with model versions" (`alias` keeps the reader's table name; `latest_version` moves the unpinned `ref`). | Partial | Versioned models cover contract breaks. A view that switches readers between rebuilt copies of the same dataset is not described. |

## Chapter 5. Data value (データの価値)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Static Joiner (静的ジョイン) | Enrich records with a reference dataset that changes slowly. | [modeling-conventions](../../modeling-conventions/SKILL.md) "2. Keep history: a type 2 dimension" (point-in-time join); [modeling-conventions](../../modeling-conventions/SKILL.md) "4. Conformed dimensions"; [principle-declare-the-grain](../../principle-declare-the-grain/SKILL.md) (check the join against both grains). | Covered | Measured: joining the current dimension restated last month's revenue; the point-in-time join did not. |
| Dynamic Joiner (動的ジョイン) | Join two datasets that both keep changing, matching records by time. | Nothing. No skill covers joins between two moving datasets or time-bounded matching. | None | The grain and fan-out rules still apply to the result. |
| Wrapper (ラッパ) | Keep the original record intact and wrap it with added attributes. | Nothing. The staging layer renames and casts; it does not wrap. | None | - |
| Metadata Decorator (メタデータ装飾) | Add technical columns (load time, run id, source) to each record. | [ingest-patterns](../../ingest-patterns/SKILL.md) "Before writing the model" (the load column `_loaded_at`); [ingest-patterns](../../ingest-patterns/SKILL.md) "Keep the latest row per key" (the table must keep the order and load columns). | Partial | The load-time column is required and used. Run id and source columns are not specified. |
| Distributed Aggregator (分散集約) | Aggregate data that is spread over several nodes or partitions. | Nothing. [principle-declare-the-grain](../../principle-declare-the-grain/SKILL.md) and [principle-reconcile-the-count](../../principle-reconcile-the-count/SKILL.md) check an aggregate's correctness, not where it runs. | None | - |
| Local Aggregator (ローカル集約) | Aggregate where the data already sits together, with no shuffle. | Nothing. [modeling-conventions](../../modeling-conventions/SKILL.md) "3. Partition and cluster a BigQuery table" clusters for filters and joins, not to avoid a shuffle. | None | - |
| Incremental Sessionizer (インクリメンタルセッション分割) | Group events into sessions batch by batch, completing sessions across batches. | Nothing. No skill mentions sessionization. | None | - |
| Stateful Sessionizer (ステートフルセッション分割) | Group events into sessions in a long-running job that keeps open sessions in state. | Nothing. No skill mentions sessionization. | None | - |
| Bin Pack Orderer (ビンパック順序付け) | Reorder records into bins so each bin can be processed in order. | Nothing. | None | The only ordering rule is to order versions by a sequence, never by arrival ([ingest-patterns](../../ingest-patterns/SKILL.md) "Before writing the model"). |
| FIFO Orderer (FIFO順序付け) | Process records in the order they were produced. | Nothing. [ingest-patterns](../../ingest-patterns/SKILL.md) "Apply a change feed" orders by commit sequence and rejects arrival order, which is a different guarantee. | None | - |

## Chapter 6. Data flow (データフロー)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Local Sequencer (ローカルシーケンサ) | Run dependent steps of one pipeline in order, each after the last succeeded. | [pipeline-ops](../../pipeline-ops/SKILL.md) "6. Retries and timeouts" (loader, freshness gate, build, watch, each starting after the one before). | Partial | The ordering rule is written and the gate is measured. No DAG or scheduler configuration was written or run. |
| Isolated Sequencer (分離シーケンサ) | Chain separate pipelines through the readiness of their data, not through a shared scheduler. | [pipeline-ops](../../pipeline-ops/SKILL.md) "6. Retries and timeouts" ("two schedules twenty minutes apart build yesterday's data on the day the loader runs late"); [pipeline-ops](../../pipeline-ops/SKILL.md) "3. Watch production" (freshness gate). | Partial | The argument against clock offsets is made. A cross-pipeline dependency mechanism is not given. |
| Aligned Fan-In (整列ファンイン) | Start a step only when every upstream dataset for the same period is ready. | [pipeline-ops](../../pipeline-ops/SKILL.md) "3. Watch production" (age check on every source; `dbt source freshness` gates the build). | Partial | Every source is gated. Waiting for the same period across several upstreams is not specified. |
| Unaligned Fan-In (非整列ファンイン) | Start a step from upstreams that are ready for different periods. | Nothing. | None | - |
| Parallel Split (並列分岐) | Send the same input to several independent branches at once. | Nothing. [swarm](../../swarm/SKILL.md) fans out agents, not data. | None | - |
| Exclusive Choice (排他的選択) | Route a run to exactly one branch based on a condition. | Nothing. | None | - |
| Single Runner (シングルランナ) | Allow only one run of a pipeline at a time. | [principle-separate-before-serializing-shared-state](../../principle-separate-before-serializing-shared-state/SKILL.md) (serialize structurally when one writer is a real invariant); [principle-rerun-safely](../../principle-rerun-safely/SKILL.md) (overlap). | Partial | Principle only. No scheduler setting (for example, one active run) is given. |
| Concurrent Runner (並列ランナ) | Allow runs to overlap safely. | [principle-rerun-safely](../../principle-rerun-safely/SKILL.md) (retries, overlaps, backfills converge); [principle-separate-before-serializing-shared-state](../../principle-separate-before-serializing-shared-state/SKILL.md) (give each run its own partition or key). | Partial | Principle only. No concurrency limit or isolation procedure is given. |

## Chapter 7. Data security (データセキュリティ)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Vertical Partitioner (security) (垂直分割（セキュリティ）) | Split sensitive columns from the rest into separate tables with separate access. | [data-protection](../../data-protection/SKILL.md) "1. Classify every field" (sensitive only in `restricted` models); [data-protection](../../data-protection/SKILL.md) "4. Restrict and mask columns" (drop, authorized view in its own dataset). | Covered | Measured with `check_classification.py`: a personal column in a broad mart is reported as `EXPOSED`. |
| In-Place Overwriter (インプレース上書き) | Remove a person's data by rewriting existing data in place. | [data-protection](../../data-protection/SKILL.md) "7. Erase one person" (inventory, delete by key from every persisted model and snapshot, `erasure-proof.sql`, count time travel). | Covered | Measured on DuckDB. On BigQuery, the proof ran after a `DELETE` (table clear, `ok` 1; a pre-delete table snapshot and time travel still held the row). Not run: the proof on a table with row access policies. |
| Fine-Grained Accessor for Tables (テーブルへの細粒度アクセス制御) | Restrict access to rows and columns of one table. | [data-protection](../../data-protection/SKILL.md) "3. Restrict rows" (row access policies) and [data-protection](../../data-protection/SKILL.md) "4. Restrict and mask columns" (policy tags, masking). | Covered | Row policies ran on BigQuery. Policy tags and data masking are written from documentation, not run. |
| Fine-Grained Accessor for Resources (リソースへの細粒度アクセス制御) | Grant access per resource (dataset, bucket, job) at the smallest scope. | [data-protection](../../data-protection/SKILL.md) "2. Least privilege" (role and scope per principal, dbt `grants`) for tables; [data-delivery](../../data-delivery/SKILL.md) "6. Infrastructure as code" (datasets, service accounts, buckets, in Terraform). | Partial | Table level only is run: granting `grants` needs `bigquery.tables.setIamPolicy`; written from the IAM reference, not run with a Data Editor-only account. Dataset, service account, and bucket grants are in `iac.tf`, which passed `terraform validate` only and was not applied. |
| Encryptor (暗号化) | Encrypt data at rest or in transit, with managed or client-held keys. | Nothing. The skills use a keyed hash, which is not encryption. | None | - |
| Anonymizer (匿名化) | Irreversibly remove the link between data and a person. | [data-protection](../../data-protection/SKILL.md) "1. Classify every field" (drop, or aggregate away); [data-protection](../../data-protection/SKILL.md) "4. Restrict and mask columns" ("drop the column" first). | Partial | The skill states it does not check group sizes, so small groups can still identify a person. |
| Pseudo-Anonymizer (擬似匿名化) | Replace identifiers with a reversible or keyed substitute. | [data-protection](../../data-protection/SKILL.md) "4. Restrict and mask columns" (keyed hash with the key outside the SQL). | Covered | Measured: an unkeyed hash was reversed from a candidate list; the keyed token was not. The token stays personal data. |
| Secrets Pointer (シークレットポインタ) | Refer to a secret by name; keep the value in a secret store. | [data-delivery](../../data-delivery/SKILL.md) "2. Keep secrets out of the repository" (`DBT_ENV_SECRET_` variables from the CI secret store or Secret Manager, credential fields only). | Covered | Loaders and DAG code outside dbt get the rule, not a worked Secret Manager example (coverage matrix row D5). |
| Secretless Connector (シークレットレス接続) | Connect with short-lived federated identity, so no stored credential exists. | [data-delivery](../../data-delivery/SKILL.md) "2. Keep secrets out of the repository" (`method: oauth`, Workload Identity Federation); [data-delivery](../../data-delivery/SKILL.md) "4. Deploy after the merge, and roll back" (deploy identity limited to `main`). | Covered | The federation setup in `iac.tf` passed `terraform validate` and was never applied. |

## Chapter 8. Data storage (データストレージ)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Horizontal Partitioner (水平分割) | Split a table by rows, usually by date, so queries read fewer rows. | [modeling-conventions](../../modeling-conventions/SKILL.md) "3. Partition and cluster a BigQuery table" (column, granularity, `require_partition_filter`); [cost-check](../../cost-check/SKILL.md). | Covered | Ran on BigQuery: partition counts, pruning, and what `require_partition_filter` refuses. |
| Vertical Partitioner (storage) (垂直分割（ストレージ）) | Split a wide table by columns into tables that are read or stored differently. | Nothing for the storage purpose. The security purpose is covered under chapter 7. | None | Columns are only split for access control, not for read cost or width. |
| Bucket (バケット) | Group records by a key hash so related records sit together. | [modeling-conventions](../../modeling-conventions/SKILL.md) "3. Partition and cluster a BigQuery table" (clustering on the columns queries filter or join on). | Partial | BigQuery clustering is the closest form. Hash bucketing for file formats is not covered. |
| Sorter (ソート) | Keep records sorted inside storage so scans can skip blocks. | [modeling-conventions](../../modeling-conventions/SKILL.md) "3. Partition and cluster a BigQuery table" (clustering order, up to four columns). | Partial | BigQuery clustering sorts by its columns. Sorting inside files of an open table format is not covered. |
| Metadata Enhancer (メタデータ拡張) | Store extra statistics or metadata so readers can skip data. | Nothing. | None | - |
| Dataset Materializer (データセット実体化) | Precompute and store a view's result so reads are cheap. | [modeling-conventions](../../modeling-conventions/SKILL.md) "1. Layers" (materialization per folder: views, tables, incremental); [ingest-patterns](../../ingest-patterns/SKILL.md) "Pick the strategy". | Covered | Measured: staging built as `VIEW`, marts as `BASE TABLE`. Materialized views are not discussed. |
| Manifest (マニフェスト) | Keep a list of the files that make up a dataset so readers need no listing. | Nothing. dbt's `manifest.json` is a different artifact (project state), not a dataset file list. | None | - |
| Normalizer (正規化) | Store each fact once in separate related tables. | [modeling-conventions](../../modeling-conventions/SKILL.md) "4. Conformed dimensions" (one dimension per entity); [principle-define-once](../../principle-define-once/SKILL.md). | Partial | Dimension sharing is covered. No guidance on when to normalize. |
| Denormalizer (非正規化) | Store joined, redundant data to make reads cheap. | [modeling-conventions](../../modeling-conventions/SKILL.md) "1. Layers" (marts at a declared grain); [modeling-conventions](../../modeling-conventions/SKILL.md) "2. Keep history: a type 2 dimension" (the attribute as of the fact goes on the fact). | Partial | Marts and one case of copying an attribute onto the fact are written. The trade-off is not discussed. |

## Chapter 9. Data quality (データ品質)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| AWAP (Audit-Write-Audit-Publish) (AWAP（監査-書き出し-監査-公開）) | Write to a hidden place, audit it, and publish only if the audit passes. | [data-delivery](../../data-delivery/SKILL.md) "3. Check every pull request in CI" (scratch build plus verify skill); [data-delivery](../../data-delivery/SKILL.md) "4. Deploy after the merge, and roll back" (manifest published only after a successful build); [pipeline-ops](../../pipeline-ops/SKILL.md) "4. Severity and routing" (`block` stops downstream nodes). | Partial | Covered before merge and by build ordering. A production write to a hidden table, audited, then swapped in, is not described. |
| Constraints Enforcer (制約強制) | Reject data that breaks declared rules (types, nulls, uniqueness, ranges). | [test-first-data](../../test-first-data/SKILL.md) (contracts, `unique`, `not_null`, `relationships`); [principle-contract-the-schema](../../principle-contract-the-schema/SKILL.md); [quality-watch](../../quality-watch/SKILL.md) "8. Watch production" (`accepted-range.sql`). | Covered | - |
| Schema Compatibility Enforcer (スキーマ互換性強制) | Block a schema change that would break existing readers or writers. | [schema-diff](../../schema-diff/SKILL.md) (each difference and what it breaks); [data-delivery](../../data-delivery/SKILL.md) "3. Check every pull request in CI" (`UnversionedBreakingChange` as an error). | Covered | Measured on dbt-duckdb and dbt-bigquery. |
| Schema Migrator (スキーマ移行) | Move a dataset and its readers from one schema to the next. | [principle-expand-then-contract](../../principle-expand-then-contract/SKILL.md); [ingest-patterns](../../ingest-patterns/SKILL.md) "Set on_schema_change"; [data-delivery](../../data-delivery/SKILL.md) "5. Break a contract with model versions". | Covered | - |
| Offline Observer (オフライン観測) | Compute quality metrics on stored data after it is written. | [quality-watch](../../quality-watch/SKILL.md) "8. Watch production" (age, volume, accepted range on a schedule, read-only); [pipeline-ops](../../pipeline-ops/SKILL.md) "3. Watch production". | Covered | - |
| Online Observer (オンライン観測) | Measure quality on records while the job processes them. | [pipeline-ops](../../pipeline-ops/SKILL.md) "4. Severity and routing" (dbt tests inside `dbt build`). | Partial | Tests run inside the build, on the built table. Per-record metrics from a running job are not covered. |

## Chapter 10. Data observability (データ観測)

| Pattern | Problem | dstack skill or principle | Status | Notes |
| --- | --- | --- | --- | --- |
| Flow Interruption Detector (フロー中断検出) | Notice that data stopped arriving. | [quality-watch](../../quality-watch/SKILL.md) "8. Watch production" (`age.sql`, `volume.sql`); [pipeline-ops](../../pipeline-ops/SKILL.md) "3. Watch production" (`source-stopped`). | Covered | Measured: after five hours with no load, the age check failed while the layer check passed. |
| Skew Detector (スキュー検出) | Notice uneven data distribution across partitions or keys. | [modeling-conventions](../../modeling-conventions/SKILL.md) "3. Partition and cluster a BigQuery table" (`partition-profile.sql` reports the busiest day); [pipeline-ops](../../pipeline-ops/SKILL.md) "3. Watch production" (`volume.sql`, one period against the baseline). | Partial | A one-off profile and a period-level volume check exist. Nothing watches key or partition skew over time. |
| Lag Detector (ラグ検出) | Measure how far the target is behind the source. | [quality-watch](../../quality-watch/SKILL.md) "8. Watch production" (`age.sql`); [quality-watch](../../quality-watch/SKILL.md) "3. Write the checks" (`freshness.sql`, newest period on both layers). | Covered | - |
| SLA Misses Detector (SLAミス検出) | Count the times a delivery missed its promised time. | [pipeline-ops](../../pipeline-ops/SKILL.md) "2. Write the freshness promise" (threshold, miss, objective over a window); [pipeline-ops](../../pipeline-ops/SKILL.md) "4. Severity and routing". | Partial | Measured through the example watch: exit codes and `ALERT` lines per miss. Nothing counts misses over the objective's window (30 days in the example); whether the objective is met is not computed by any check (coverage matrix R2). |
| Dataset Tracker (データセット追跡) | Record which datasets feed which (table-level lineage). | [lineage-impact](../../lineage-impact/SKILL.md) (dbt readers and exposures, readers outside dbt, `INFORMATION_SCHEMA.JOBS`); [data-delivery](../../data-delivery/SKILL.md) "8. Retire a table or pipeline" (`orphans.sql`). | Partial | Lineage is found on demand per change. A standing lineage record or platform catalog is out of scope (coverage matrix row G6). |
| Fine-Grained Tracker (細粒度追跡) | Record lineage at column or record level. | [schema-diff](../../schema-diff/SKILL.md) (column-level differences); [lineage-impact](../../lineage-impact/SKILL.md) (which rows move, compared per key). | Partial | Column and row impact is checked per change. No column-level lineage record is kept. |

## Gaps

Patterns with no dstack coverage, by chapter:

- Chapter 2. Data ingestion: Compactor
- Chapter 3. Error management: Dead-Letter
- Chapter 5. Data value: Dynamic Joiner, Wrapper, Distributed Aggregator, Local Aggregator, Incremental Sessionizer, Stateful Sessionizer, Bin Pack Orderer, FIFO Orderer
- Chapter 6. Data flow: Unaligned Fan-In, Parallel Split, Exclusive Choice
- Chapter 7. Data security: Encryptor
- Chapter 8. Data storage: Vertical Partitioner (storage), Metadata Enhancer, Manifest

The Partial rows mostly share three causes:

- dstack stops at the dbt and BigQuery layer. The orchestrator, the streaming job, and the source database are outside it (readiness, triggers, sequencing, runners, checkpoints).
- A principle states the rule but no procedure or check follows (transactional writes, single and concurrent runners).
- A check exists after the fact, but nothing watches while the data moves (late data, filters, online observation).
