---
name: source-landing
description: "Get data from a source system into the warehouse's raw layer and prove it all arrived: pick the extraction pattern (change feed, API pull, file drop, SaaS export, stream) from what the source can give, store the cursor, decide how order, duplicates, deletes, and a source schema change are handled for that pattern, land every delivery unchanged in an append-only raw table with a receipt per delivery and the evidence of when and how it was extracted, and check receipts against the raw table to find a missing, short, repeated, or skipped delivery. Use when connecting a new source, choosing how to extract from one, designing the raw layer or the loader's records, when a source resends, skips, or changes a delivery, when nobody can say what the loader read and when, before ingest-patterns builds the model on top, or for /source-landing."
---

# Source landing

**ingest-patterns** builds the model *from* a raw table: it ranks versions, filters incrementally, applies deletes, quarantines bad rows, and backfills. It cannot repair what never reached the raw table, or reached it with nothing to say where it came from. This skill covers the other side of that boundary: how data leaves the source, and what the raw layer promises about it.

| question | skill |
| --- | --- |
| Which extraction pattern fits this source, and what must the extractor store between runs? | this skill |
| How is a delivery landed, and what record says it arrived whole? | this skill |
| Did every delivery arrive, once, in sequence, with the rows the source reported? | this skill (`landing-checks.sql`) |
| What does a re-sent delivery or a late row do to a model? | **ingest-patterns** |
| How are changes ordered, deletes applied, bad rows quarantined, a window backfilled? | **ingest-patterns** |
| How old may the data be, and who is told when it is older? | **pipeline-ops** |

The **rerun-safely**, **reconcile-the-count**, **contract-the-schema**, and **state-the-freshness** principle skills say what a load must guarantee. This skill sets the guarantees that have to hold before the first dbt model runs.

Only `references/landing-checks.sql` ran. It ran on SQLite in `tests/source-landing-sql.test.mjs`, on synthetic deliveries. Every other statement here is a design rule, marked *design rule, not run*, or a claim about a source system that the reader must confirm in that source's own documentation (marked *confirm*). No pattern below ran against a real source, a real warehouse, or BigQuery.

## 1. Ask the source five things

Write the answers down before choosing a pattern. They extend ingest-patterns' five facts (key, order column, load column, delete signal, lateness), which are still written down afterwards, from what the raw table holds.

| question | why it decides the pattern |
| --- | --- |
| **What can the source give?** A change log, a query interface, files, an export, a stream. | It limits the patterns to the ones it supports. Do not ask a source for what it cannot give, such as deletes from an API that lists only live rows. |
| **Can it replay?** How far back can the extractor re-read after a failure or a bug in its own code? | No replay means a missed delivery is gone. Land everything and keep the raw copy for as long as the window cannot be re-read. |
| **What orders its rows?** A commit sequence, a cursor, an update time, nothing. | Without an order that the source assigns, order can only be reconstructed from arrival, which ingest-patterns forbids. |
| **How does a delete show?** A delete event, a flag, absence from a full listing, nothing. | It decides whether a delete can be captured at all, or only found by comparing against a periodic full extract. |
| **Who tells you about a schema change, and how early?** | It decides whether section 5 is a notice you can plan for or a drift you detect after the fact. |

Also ask what the extraction may cost the source: a quota, a lock, a load on a production database. An extractor that slows the source down gets switched off by its owner. *Design rule, not run.*

## 2. Pick the extraction pattern

| pattern | the source gives | fits | does not fit |
| --- | --- | --- | --- |
| **Change feed (CDC)** | an ordered log of inserts, updates, and deletes, with a sequence | tables that change often, deletes that matter, history of every version | a source with no log access, or a table small enough to extract whole |
| **API pull** | a query interface, paged, with a filter on time or a cursor | SaaS and internal services without a log or an export | large volumes under a rate limit, deletes the API does not list |
| **File drop** | files left in a bucket or on a server, by the producer's schedule | batch exchange with another team or company, exports a producer controls | anything needing minutes of freshness, files without a stable name or manifest |
| **SaaS export** | a bulk export the vendor generates, on demand or on a schedule | full histories and reports the API pages too slowly to read | near-real-time needs; exports that change shape without notice |
| **Stream** | a continuous, partitioned feed of events | events that must land within seconds, high-volume appends | needs for a transactionally consistent snapshot of a table |

When two fit, prefer the one that gives the source's own order and its own delete signal over the one that is easier to write. A pull by update time looks simpler than a change feed, and it never sees a hard delete. *Design rule, not run.*

If the table is small enough to extract whole on every run within the source's tolerance, do that. A full extract has no cursor to lose and no gap to find, and a delete is the absence of a key. It costs the source more, and ingest-patterns' table-rebuild rule applies on the warehouse side.

## 3. What each pattern needs from the extractor

For every pattern, the extractor stores what it needs to continue, and writes it only after the delivery has landed and its receipt is written, so a crash between the two repeats a delivery and never skips one. *Design rule, not run.*

### Change feed

- **Cursor**: the last sequence landed (a log position or commit number). A feed that restarts from an older position than the stored one delivers rows twice. Land them, and let ingest-patterns' stored-row check drop the older ones.
- **First run**: a feed carries changes, not the table. Take a consistent snapshot, record the sequence it is as of, and start the feed from that sequence. A feed started from "now" after the snapshot misses the changes in between, and one started before it repeats them. Repeating is the safe error. *Confirm* how the source tool takes the snapshot and reports its position.
- **Order**: the source's sequence, never arrival. Land the sequence unchanged in its own column.
- **Duplicates**: expect them (at-least-once). Land them. Do not drop them in the extractor.
- **Deletes**: land the delete event as a row with its sequence. ingest-patterns' tombstone rules apply on top.
- **Schema change**: a column added at the source can arrive in the middle of a feed. Section 5.

### API pull

- **Cursor**: prefer a cursor or a change-time filter the API documents. Pull from the stored cursor minus a lookback at least as long as the API's own delay in showing a changed row (*confirm*; it is the lateness fact in ingest-patterns). The lookback re-reads rows on purpose, which the next section accepts as overlapping windows.
- **Paging**: page by a stable key the API orders by. Paging by offset over a table that changes shifts rows between pages and skips or repeats them. Record the number of pages and rows each delivery returned.
- **Limits**: honor the rate limit and back off on a throttling response. A retry is a repeat of the same request, so it lands once under the same `delivery_id`, not twice.
- **Deletes**: usually absent. Pull a full list of keys on a schedule and compare it with the warehouse's keys (the **compare-periods.sql** check in ingest-patterns), or use the API's own deleted-records endpoint when it has one (*confirm*).
- **Page failure**: a page that fails after others succeeded fails the delivery. Land nothing, or land the delivery with an incomplete receipt marker the checks below flag as a count mismatch, and never a quiet partial load. *Design rule, not run.*

### File drop

- **Identity**: a file's name and size are not its identity. Hash the bytes, and use the producer's manifest or a count line to say how many rows the file should hold.
- **Completeness**: pick up a file only when the producer says it is done: a trailer, a manifest, a marker file written last. A file read while it is still written lands short.
- **Resends**: a producer that sends the same content again under a new name has the same `content_hash`. Land it under its own delivery, and let `landing-checks.sql` report it as resent.
- **Order**: the producer's file sequence or the window each file covers, never the time it arrived.
- **Deletes**: only in a full file, as absence. A delta file needs a delete column; ask the producer.

### SaaS export

- **Shape**: an export is a snapshot as of a time the vendor reports (*confirm*; some report only when the job finished). Record the time the vendor gives, not only the time you downloaded it.
- **Full or incremental**: a full export makes every delivery self-contained and finds deletes by absence; an incremental one needs the API pull rules above for its cursor.
- **Change in shape**: vendors rename and retype export columns. Section 5 applies to every delivery of this pattern.

### Stream

- **Order**: only within a partition, if the stream says so (*confirm*). Land the partition and the offset with each record, and do not assume order across partitions.
- **Duplicates**: assume at-least-once unless the stream's documentation promises otherwise, and even then land the record's own key so a duplicate can be found. A de-duplication the stream offers can be best effort and time-limited. BigQuery's documentation describes its `insertId` de-duplication as best effort, for up to one minute (BQ-ING in the coverage matrix); it is not a guarantee to build on.
- **Cursor**: the committed offset per partition, committed after the batch landed.
- **Batches**: land micro-batches, not single records, and write one receipt per batch, so receipts stay countable. A delivery here is the batch.

## 4. Land it: the raw layer

A raw table keeps what the source sent, as it sent it, with a trail of how it arrived. It is where an investigation starts, so it must not be repaired, deduplicated, or typed. *Design rule, not run.*

**Naming and grain.**

- One dataset per source system, named `raw_<source>`, and one table per source entity, named for the entity (`raw_<source>.orders`). The staging model `stg_<source>__orders` (the **modeling-conventions** skill's section 1) is the only reader through `source()`.
- One row per delivered record, not per business key. Two versions of an order are two rows. The key and the order column are columns of the record, not the grain of the table.
- **Append-only.** Nothing updates or deletes a raw row, except retention under the **data-protection** skill's rules. Reprocessing reads raw again; it never edits it.

**Columns on every raw table.** The source's own columns, as text or as the source's native type when the loader preserves it (ingest-patterns lands as text so that a bad value reaches the warehouse), plus these, whose names start with an underscore so they cannot clash with a source column:

| column | holds |
| --- | --- |
| `_delivery_id` | the delivery this row arrived in (one request, one file, one batch); the join to the receipt |
| `_record_ordinal` | the row's position in the delivery, for a unique tiebreaker and to find a row in the original file |
| `_extracted_at` | the time the extractor read the source (section 4, evidence) |
| `_loaded_at` | the time the loader wrote the row, the load column in ingest-patterns |
| `_source_position` | the source's own position for the row, when it has one: log sequence, partition and offset, file name and line |

**Receipt.** One row per delivery, in `raw_<source>._receipts`, written after the rows landed. It is separate from the raw table so a delivery that landed nothing still has a record, and so a delivery with no receipt shows.

| column | holds |
| --- | --- |
| `delivery_id` | unique; derived from the request or file, so a retry reuses it |
| `entity` | the raw table it landed in |
| `seq` | the extractor's counter, +1 per delivery of the entity, or null when it has none |
| `window_start`, `window_end` | the source-side range the delivery covers, in the source's time or sequence |
| `expected_rows` | the count the source, the manifest, or the API reported, **not** the count the loader wrote |
| `content_hash` | a hash of the delivered bytes or the page bodies |
| `columns_hash` | a hash of the delivery's column names and types, for section 5 |
| `extracted_at`, `received_at` | when the source was read, when the delivery reached the warehouse |
| `extractor_version` | which version of the extractor code ran |

**Evidence of extraction.** An investigation after a wrong number needs to say what was asked and when. Keep with each delivery, in the receipt or a side table keyed by `delivery_id`: the request (endpoint and parameters, file path, query text, topic and partitions) and the source's own position when it reports one (cursor, log position, snapshot time, vendor job id). Keep no credentials, tokens, or connection strings in it. *Design rule, not run.*

`_extracted_at` is the time the extractor read the source, taken before the read starts and kept as the delivery's window boundary when the source has no time of its own. It is **not** `_loaded_at`: a file extracted at 02:00 and loaded at 09:00 is stale by seven hours at the moment it lands, and a freshness check on `_loaded_at` cannot see that (**state-the-freshness**).

**A re-extraction is a new delivery.** A reload of a window, a backfill, or a retry after a failed receipt each gets a new `delivery_id` (except a retry of the same request, which reuses it), and old raw rows stay. ingest-patterns' backfill reads the window again from raw, and a re-extraction from the source adds rows to it.

## 5. When the source changes its schema

*Design rule, not run*, except where it names a check from another skill.

1. **Land without breaking.** The raw table takes the new column or keeps the old shape; it must never reject a delivery because of a column. Land as text, or in a semi-structured column when the loader supports it, so a retyped column still lands.
2. **Notice it.** Compute `columns_hash` of each delivery and compare it with the previous delivery of the entity. A different hash opens a schema change item for the entity. The **schema-diff** skill classifies a built table's schema, and its classes (added, removed, retyped) are the vocabulary to use.
3. **Do not let it pass silently downstream.** ingest-patterns sets `on_schema_change` on every incremental model, and the staging model selects columns by name. A new column then waits for a decision instead of a quiet drop (ingest-patterns measured this on dbt-duckdb).
4. **Ask the producer, in writing.** Name the owner of the source (from the spec) and ask for notice before a change. That agreement is the producer contract that I5 in the coverage matrix marks as not covered; this skill does not provide one.
5. **A removed or renamed column** shows as a column that is all null from some delivery on. The staging model's `not_null` or volume checks (**quality-watch**) catch it only when the column is in them. Record which raw columns the models read, so a removal is traced to its readers (**lineage-impact**).

## 6. Prove that every delivery landed

[landing-checks.sql](references/landing-checks.sql) reads the receipts of one stream (one source, one entity) and the raw table, and returns one row per delivery:

- `count_ok`: the rows in the raw table equal `expected_rows` from the receipt;
- `seq_gap`: `seq` jumped by more than 1, so a delivery is missing or was never receipted;
- `window_gap`: the window starts after every earlier window ended (the latest end among all of them, so short windows inside a long one are no gap), so source time was never extracted;
- `resent`: an earlier delivery had the same `content_hash` (a null hash is never resent). It is information, not a failure, because the raw table keeps both copies and ingest-patterns decides what a repeat does;
- `receipt = 0`: the raw table holds rows of a delivery that has no receipt;
- `ok`: a receipt exists, the count matches, and neither gap is set.

An overlapping window is not a gap, since a lookback re-reads rows on purpose. A stream with no `seq` is checked on windows and counts only.

*Measured* on SQLite, on synthetic deliveries, in `tests/source-landing-sql.test.mjs` (15 tests): a clean run passes; a delivery that landed 1 of 2 rows, or none, fails `count_ok`; an empty delivery the source reported as empty passes; a skipped sequence with contiguous windows sets `seq_gap` alone; a delivery that never arrived sets `seq_gap` and `window_gap` on the one after it; a window starting later than the previous end sets `window_gap`; an overlapping window sets neither; short windows inside an earlier long one set no gap, while a window past the latest end of all earlier ones does; deliveries with a null `content_hash` are not `resent`; a `seq` that repeats or goes backwards is not caught (`seq_gap` is forward jumps only); a delivery with a repeated `content_hash` shows `resent` and stays `ok`; five raw rows of a delivery with no receipt show `receipt` 0 and `ok` 0; and no rows on either side returns no row, which the file's header tells the reader to treat as a failure. The statement did not run on DuckDB or BigQuery. It uses window functions and `full outer join`, both of which the warehouses in this stack support (*confirm* the syntax on the warehouse in use).

Two limits the check does not remove:

- It trusts `expected_rows`. If the extractor writes the count it saw instead of the count the source reported, the check passes a short extract. Take the count from the source's side (a count query, a manifest, a trailer, a response total).
- It sees only deliveries the extractor tried to make. A scheduled run that never started has no receipt and leaves no `seq` to jump. Pair it with a freshness check on the receipts: the age of the newest `received_at` per entity against the threshold (**pipeline-ops**'s section 3 and **quality-watch**'s `age.sql`).

Run it on a schedule with the other watch checks and give it an owner and a severity (**pipeline-ops** section 4). Compare the raw table against the source's own count of keys per period with ingest-patterns' `compare-periods.sql` when the source can give one; that finds rows missing *inside* a delivery that the count of rows cannot.

## Checklist

- [ ] the five answers of section 1 are written down, and the pattern is chosen from them, with the rejected pattern and why;
- [ ] the extractor's cursor is stored after the receipt is written, and a failed run repeats a delivery instead of skipping one;
- [ ] each raw table is append-only, one row per delivered record, in `raw_<source>`, with the underscore columns of section 4;
- [ ] each delivery has a receipt with an `expected_rows` taken from the source's side;
- [ ] the request, the source's position, and `_extracted_at` are kept for each delivery, with no credentials;
- [ ] `columns_hash` is compared between deliveries, and a change opens an item with the source's owner;
- [ ] `landing-checks.sql` runs on a schedule over a window of deliveries, and each failing row is explained;
- [ ] the hand-off to ingest-patterns names the raw tables, their key, order column, load column, and delete signal.
