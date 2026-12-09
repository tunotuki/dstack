---
name: data-consumption
description: "Connect a data pipeline to the people and tools that use it: serve each defined metric and term from one place so no report defines it again, hand a stable surface to BI and extracts (contract, version, deprecation notice, handover checks), agree with each consumer what they use, how fresh and how good it will be, and how changes are announced, with personal data handled for the audience, and feed real usage back to find unread tables and retire or fix them. Use when a metric or table is about to be read by a dashboard, an extract, an analyst team, or another system, when two reports show different numbers for one metric, before the operations handover of a pipeline, when a table may no longer be used, or for /data-consumption."
---

# Data consumption

**data-delivery** moves a change from a developer to production. This skill moves data from production to the people and tools that use it, and moves what it learns about that use back. A pipeline can be built, tested, and deployed correctly and still be read by nobody, or read through a calculated field that no longer matches its definition. The four sections close that gap: one place per definition (section 1), a stable surface for readers (section 2), a written agreement with each consumer (section 3), and a usage review that feeds improvement and retirement (section 4).

It starts where the others end. The definitions come from **definition-grill** (`METRICS.md`, `GLOSSARY.md`), the model that implements each is built by the modeling skills, the freshness and quality numbers come from **pipeline-ops** and **quality-watch**, and who may see which column comes from **data-protection**. This skill does not restate any of them; it says how they reach a reader and how a reader's use reaches the owner.

Reading a table, scheduling an extract, and sharing data outside the organization are not this skill's to start. A consumer's access is granted through the roles of **data-protection** section 2 and **data-delivery** section 6, and IAM changes, production writes, and any release outside the organization wait for the user (de-mode's Autonomy section).

## 1. Serve each definition from one place

A metric is defined once (**principle-define-once**): its `METRICS.md` section names the one model that implements it. Serving it means a reader gets that model's column, not a new calculation of it. Every other place that computes the same word is a second definition, which is the failure **definition-grill** exists to find.

1. List what consumers may ask for: each `METRICS.md` section and each `GLOSSARY.md` term the spec's Delivery line or a consumer names.
2. For each metric, pick its serving surface, in this order, and stop at the first that fits:
   - **A column of the implementing mart** that the reader selects and sums. Nothing is re-expressed. Name the column after the glossary term and put the grain and the `METRICS.md` section in the column description (**modeling-conventions** section 5), because a catalog or BI tool that shows descriptions shows them at the point of use.
   - **A semantic layer** (for example dbt's MetricFlow semantic models and metrics), when the project already runs one or the consumers need slices the mart does not carry. The metric's formula then lives in the semantic layer's YAML, so `METRICS.md`'s "Implemented by" names that semantic model and the mart column is not also summed by hand elsewhere. MetricFlow lists "Don't Repeat Yourself" among its principles ([About MetricFlow](https://docs.getdbt.com/docs/build/about-metricflow)); the same rule applies here to the pair of `METRICS.md` and the YAML. Adding a semantic layer to a project that has none is a design decision for the user, not a step of this skill.
   - **A calculated field or saved query in the consumer's tool**, only for a number that is not in `METRICS.md`. A field there that re-expresses a metric of `METRICS.md` is a second definition: reconcile it with `compare-definitions.sql` from **definition-grill**, then replace it with a read of the served column.
3. A consumer who needs a cut or a rule the definition does not have is not served by editing their field. It is a new metric with its own name, settled through **definition-grill** (**C3** in the Guided path when another team already reads the original).
4. Prove one served metric per surface: the value read through the serving surface for a named period equals the value of the implementing model for the same period, row by row. Quote the compare output with at least one `same` row and no `only_in_*`, `amount_differs`, or `period_differs` row; an empty result proves nothing, because it is also what a wrong filter returns.

Where the consumers' tool keeps its own copies of definitions (workbooks, saved reports), the search of **definition-grill**'s "Before the first round" covers them; list each one found and its owner, and do not edit a consumer's report without that owner.

## 2. Hand BI and extracts a stable surface

Consumers should read a small set of tables whose shape you promise, not whatever the pipeline happens to build.

1. **Pick the published surface.** The models a consumer may read are marts (**modeling-conventions** section 1: readers read marts only), and nothing from the staging or intermediate layers. Mark them `access: public` and the others `private` or `protected`, so a dbt reader's dependency is declared; dbt enforces `access` on `ref`, not on a query run in the warehouse ([model access](https://docs.getdbt.com/docs/mesh/govern/model-access)). For a reader outside dbt, the warehouse grants are the boundary: give the readers' role access to the published datasets only, and never to the layers below. Dataset-level access is infrastructure code, and access to a single published table or view is dbt `grants`; manage each binding in one of the two, never both (**data-delivery** section 6, **data-protection** section 2).
2. **Enforce the shape.** Every published model has an enforced contract (**Q4** in the Guided path) and the schema-diff classes of **schema-diff** decide what a change is.
3. **Declare every reader.** One dbt exposure per dashboard, extract, notebook, or application, with `type`, `owner`, `url`, `maturity`, and `depends_on` naming the published models (or `metric(...)` when a semantic layer serves them) ([exposures](https://docs.getdbt.com/docs/build/exposures)). `maturity: low` marks an experiment that the contract of section 3 need not protect. A reader found only in the warehouse log (section 4) gets an exposure when it is found.
4. **Break only through versions.** A change that breaks a published shape ships as a model version with a `deprecation_date` (**data-delivery** section 5, **C2**), and the date is not earlier than the notice period in each affected consumer's contract (section 3) after the day the consumer was told. An extract that writes a file or a table for another system is a consumer too: pin it to a version, and give it the same notice.
5. **Stop the consumer's tool from reading the wrong thing.** A BI connection points at the published datasets, with a role that cannot see staging. A scheduled extract that selects `*` breaks on an added column; list the columns.

**Handover checks.** Before the first reader is pointed at a published table, each holds, with the evidence in the contract or the pull request:

- [ ] the table is one of the published surface, its contract is enforced, and its columns carry grain-first descriptions;
- [ ] the metrics it serves pass the proof of section 1 step 4;
- [ ] the reader's role sees only the published datasets, and a column the audience may not see is absent or restricted (**data-protection**, **G3** in the Guided path);
- [ ] the reader is an exposure with an owner, or a recorded reason it is not;
- [ ] the contract of section 3 is written and the consumer has seen the same text;
- [ ] a test read through the reader's own role or tool returned the expected rows (a query as that principal, or the tool's preview).

## 3. Agree with each consumer

Write one contract per consumer group and published surface from [references/consumer-contract.md](references/consumer-contract.md). It is the page that answers "who may use this, for what, how fresh, how good, and how will I be told when it changes", in numbers a check can test.

- **Who and what for.** The role of each consumer (not a person), the decision or process the data feeds, and how it is read (tool, schedule, query pattern). A use the contract does not name is not covered by its promises.
- **Freshness and quality.** Copy the numbers from the freshness promise of **pipeline-ops** section 2 and the checks of **quality-watch**; do not invent new ones here. A promise the pipeline cannot keep is raised with its owner before it is signed, not after it is missed.
- **Terms.** Link each metric and term to its `METRICS.md` or `GLOSSARY.md` entry, including the late-data and snapshot-or-latest fields: a consumer must know that a past value can be restated.
- **Personal and sensitive data.** State the table's `meta.classification` and `meta.audience` (**data-protection** section 1). A consumer inside the organization gets only what its audience may see. A release outside the organization needs, before anything leaves: the purpose and the recipient written in the contract, each column's handling (drop, aggregate, keyed hash with a key per recipient, **data-protection** section 9), the group-size measurement of `group-size.sql` for every aggregate called anonymous, the retention at the recipient, and the user's decision. The agent writes these down and stops; it does not release.
- **Change notice.** A breaking change: the notice period in days, the channel, and who is told (section 2 step 4). A non-breaking change: how consumers learn of it (release note, channel). An incident that makes the promise miss: the consumer's contact and the channel it is told through, which the Operations gate then adds to the alert lines (**pipeline-ops** section 4, **O4**).
- **Owner and review date.** The producer owner named in the freshness promise (the team address of **pipeline-ops** section 1; the Operations gate later checks that dbt, `watch.yml`, and the runbook name the same one), and a consumer owner. A contract with no review date outlives its consumers; set a date no later than the usage review of section 4.

When the work is for another team and **requirements-agreement** is in use, the contract's promises are the approved document's freshness and cost promise and acceptance criteria, not a second copy that can drift; a change to a promise is a change request there first. The agent does not sign for a consumer: the contract's Agreement line carries the consumer's own words (link or pasted reply), as in **requirements-agreement** section 2, or stays open.

## 4. Feed usage back

The pipeline learns what is read only if somebody looks. Keep the schedule and the results in the usage review record `docs/consumers/<surface>-usage-review.md` (one file per published surface, written at the Consumption gate, before any runbook exists). Run the review at least once per reporting cycle of the slowest consumer, and before any retirement. The runbook (**pipeline-ops** section 5, written at the Operations gate) links to that file and carries its schedule; this skill does not depend on the runbook.

1. **List the published tables** with the number of readers declared for each: `dbt ls --target prod --resource-type model --output json --output-keys name schema alias access`, filtered to `access: public`, joined to the exposures that name each in `depends_on` and to the contracts of section 3. Build `table_name` as `<schema>.<alias>` from that output, with `--target prod` so the schema is the production one (the dbt `alias` is the table's name in the warehouse; the model `name` is not, when they differ). `bigquery-reads.sql` spells it `dataset_id.table_id`, which is the same string.
2. **List the reads** from the warehouse's job history over a window of one full reporting cycle or 30 days, whichever is longer. On BigQuery start from [references/bigquery-reads.sql](references/bigquery-reads.sql), which is **data-protection**'s `table-access-log.sql` reshaped to one row per read and with the pipeline's own service accounts left out. Its `pipeline_accounts` list must hold every pipeline-owned principal: the deploy service account, the CI service account (it reads production through `--defer`, **data-delivery** section 3), and the read-only watch account (**pipeline-ops** section 3). Left out of the list, their reads count as a consumer's and hide an unused table. Its blind spots are the ones that file lists: reads that create no job (Storage Read API connectors, `tabledata.list`, console previews), jobs in other projects, cached results, and reads through a view, which count against the base tables. It also leaves out EXTRACT and COPY jobs, so a table exported to a file or copied to another dataset shows no read; ask the owners of any such job before calling a table `unused`. Say which are present before reading the result.
3. **Join them** with [references/unused-tables.sql](references/unused-tables.sql), filling its two placeholders. A join that matches nothing does not fail: it marks every table `unused` or `declared_unread`. So count first how many published tables have `reads > 0` in the result. If the log has rows and that count is 0, or well below the tables you know are read, the two `table_name` spellings differ (schema, alias, case, a project prefix); fix the spelling before reading any status. Each published table gets one status:

| status | meaning | what you do |
| --- | --- | --- |
| `in_use` | read in the window, and at least one declared reader | nothing; compare the readers with the contract at its review |
| `undeclared_read` | read, but no exposure or contract names a reader | find the reader from the reads, write its exposure and contract (sections 2 and 3), or tell it the table is not promised |
| `declared_unread` | a declared reader, no read seen | ask that reader. Either it stopped using the table (go to `unused`), or it reads through a path the log does not show (record the path in the contract) |
| `unused` | no read, no declared reader | a candidate for retirement, not a verdict: check the blind spots of step 2, then announce the retirement with the contract's notice period and follow **data-delivery** section 8 |

4. **Return the result to the work.** Record the date, the window, the blind spots, each table's status, and the decision per row in the usage review record, with the date of the next review; a retirement also goes through **data-modeling-docs** as a decision record. A table read by one consumer only, or a published table with a column nobody selects, is an input to the next design, not an alarm.
5. **Do not conclude from silence.** An empty read list on a pipeline that failed or paused during the window proves nothing; check the pipeline's run history for the window first (the scheduler's runs, and the watch output of **quality-watch**).

*Run*: `unused-tables.sql` ran on SQLite with synthetic rows in `tests/data-consumption-sql.test.mjs`, each status once. *Not run*: `bigquery-reads.sql` on BigQuery, and the contract template with a real consumer. Mark anything you took from them as not run when you hand over.

## 5. Hand over

The pipeline's connection to its consumers is in place when:

- [ ] every served metric reads from its implementing model or semantic model, with the compare output attached (section 1);
- [ ] the published surface, its contracts, and its exposures are listed, and the handover checks of section 2 pass for each consumer;
- [ ] each consumer has a contract with numbers, a change notice period, and a review date, and a release outside the organization is listed as waiting for the user;
- [ ] the first usage review has run, with its blind spots and one decision per table, and the next one is dated in the usage review record, which the runbook links to once it exists.

State what is not covered: consumers whose reads the log cannot see, and any contract the consumer has not yet confirmed.
