---
name: pipeline-ops
description: "Prepare a data pipeline to run in production: name its owner, write its freshness promise as an SLO, schedule quality-watch's checks read-only against production with a severity and a route for each, write a runbook with a first step per alert, set retries and timeouts by failure class, gate the build on source freshness, and put cost guards on a schedule (bytes billed per day, custom quotas, budget alerts, partition expiration). Use before a pipeline's first scheduled production run, when an alert has no owner or no runbook, when a source stopped and a reader found it first, when a job retries forever or never, when a bill surprised someone, or for /pipeline-ops."
---

# Pipeline ops

A pipeline that passed every check before merge still stops, loads half a day, and fails at 3 a.m. This skill writes what has to exist around it before its first scheduled run in production: an owner, a freshness promise, a watch that runs the checks against production, a severity and a route for every alert, a runbook, a retry and timeout policy, and cost guards. The **state-the-freshness**, **rerun-safely**, and **price-the-scan** principle skills say what each one protects.

Behavior marked *measured* ran on dbt Core 1.12.7 with dbt-duckdb 1.11.1 in `tests/dbt/ops_scenarios.py`, against the synthetic pipeline in [`references/example/ops-shop/`](references/example/ops-shop/), and the quoted output is what that run printed. BigQuery behavior is in [references/bigquery.md](references/bigquery.md), each statement marked with whether it ran on BigQuery.

Scheduling a job in production, changing a quota, a budget, or a table's expiration, and granting a role are production changes. Write them down for the user to apply. de-mode's Autonomy section pauses production writes, IAM changes, and deploys; treat a schedule, a quota, and a budget the same way.

## 1. Name the owner

Every pipeline, and every table a reader uses, has one owner: a team address that will still be read after the author leaves, not a person. Write it where the tools see it, as dbt `meta: {owner: <address>}` on the models or a dbt `group` with an owner, and in the watch's configuration and the runbook. An alert with no owner pages nobody. If nobody accepts the pipeline, tell the user and do not schedule an alert that has no recipient.

## 2. Write the freshness promise

A freshness target without a measurement, a definition of a miss, and someone to tell is a wish. Fill this form in the runbook, one per promise:

| field | what to write |
| --- | --- |
| What is measured | the age of the newest row by the column the loader writes (`_loaded_at`), never the event time, and the check that measures it |
| How often | the watch's schedule |
| Threshold | the largest age readers accept: their deadline minus the time to repair |
| A miss | one measurement above the threshold, or a measurement that could not run |
| Objective | how many misses are allowed in a window, such as 7 of 720 hourly measurements in 30 days |
| When the objective is spent | what the owner stops doing until the cause is fixed |
| Who is told | who is paged on a miss, and when the readers are told |
| dbt freshness | `warn_after` and `error_after` on the source, matching the threshold |

Measure the load column. An event-time measurement calls a source stale when old events arrive late, and calls it fresh when a backfill rewrites last month. A measurement that could not run is a miss, because nobody was watching.

## 3. Watch production

The production watch is quality-watch's generated `verify-<pipeline>` skill with a `watch` command: its checks, run read-only against the production target on a schedule. Section 8 of **quality-watch** writes it. [`references/example/ops-shop/`](references/example/ops-shop/) is a complete one: `watch.yml`, five checks, `scripts/watch.py`, and `RUNBOOK.md`.

Which checks to schedule:

- **The age of the newest load against the clock**, on every source, from quality-watch's `age.sql`. A freshness check between two layers still passes when neither layer receives rows. *Measured*: with no load for five hours, the age check failed with `age_minutes` 319 against a threshold of 180, and the layer check between `stg_orders` and `fct_daily_orders` passed.
- **Grain** on every table a reader uses (`grain.sql`), and **layer freshness** (`freshness.sql`) on every mart, for a build that did not run.
- **Volume** (`volume.sql`): the newest complete period's row count against the average of the periods before it. *Measured*: a day that stopped loading at 10:00 had 20 rows against an average of 48; every dbt test and the grain, freshness, and range checks passed, and only the volume check failed. A day loaded twice under new ids (96 rows) failed it too, while the grain check passed. Its bounds are inclusive: 24 rows against 48 with `min_ratio` 0.5 passes.
- **Accepted range** (`accepted-range.sql`) on amounts readers sum: a value no order can have.

Run the watch with a credential that can only read, never with the pipeline's own, and never let it build: `dbt show` selects and writes no model. On BigQuery, set `maximum_bytes_billed` in the watch's profile and price each check with **cost-check**, times the runs per day.

Run `dbt source freshness` before the build, as its gate. `dbt build` does not check source freshness. *Measured*: on a source five hours stale, `dbt source freshness` exited 1 with `ERROR STALE freshness of raw.orders`, and `dbt build` exited 0, rebuilding the same rows. On BigQuery, freshness from table metadata (no `loaded_at_field`) measures the last write, not the load time in the rows; set `loaded_at_field` (see [bigquery.md](references/bigquery.md)).

## 4. Severity and routing

Every check and every dbt data test gets one severity. Decide it by what the failure does to a reader:

| severity | when | where it goes | in dbt or the watch |
| --- | --- | --- | --- |
| block | the failure corrupts a number readers use: a repeated key, a broken relationship, a contract break | stops the build, so readers keep the last good build | `severity: error` |
| page | someone must act before the freshness promise breaks: a stopped source, a mart that did not build, a repeated key in production | the owner's on-call route | a watch check with `severity: page` |
| ticket | a number is suspect but the next working day is soon enough: a volume outside its band, a value out of range, a column with more nulls | the owner's queue | `severity: warn`, or a watch check with `severity: ticket` |

What dbt does with each, *measured*:

- A failing `warn` test exits 0 and prints `WARN 1`. `store_failures: true` keeps the failing rows in a table in the `<schema>_dbt_test__audit` schema, which is what the ticket links to.
- An `error` test exits 1, and `dbt build` skips every node downstream of it. The failing `unique` test on `stg_orders` printed `FAIL 1 unique_stg_orders_order_id` and skipped `fct_daily_orders`, so the mart kept the last good day.

A check that cannot run pages `watch-broken`: a check that errors, times out, or returns no rows is not a pass. *Measured*: with `raw.orders` renamed, the example watch exited 3 and printed `ALERT page watch-broken`.

Every alert line names the pipeline, the check, the owner, the route, and the runbook section, so whoever receives it at 3 a.m. starts from the right page. The example watch prints `ALERT page source-stopped pipeline=ops-shop check=raw_orders__age owner=orders-data@example.com route=orders-data on-call rota runbook=RUNBOOK.md#source-stopped`. It exits 0 when every check passes, 1 when only tickets failed, 2 on a page, and 3 when the watch is broken, so a scheduler can route on the exit code. Delivering the alert is the scheduler's job: its failure notification, or a step that forwards the `ALERT` lines to the route. The watch alerts on every run until the check passes; send pages through a tool that groups repeats.

## 5. Write the runbook

Write `RUNBOOK.md` beside the pipeline in the format of [references/runbook-format.md](references/runbook-format.md): the pipeline's facts, the freshness promise, and one section per alert, named exactly as the alert, with its first step. The first step is one read-only query or command whose answer tells which branch of "Then" to take. *Measured*: the example's `source-stopped` first step, run against the stopped pipeline, returned the last six load hours with the newest five hours ago.

Before handing over, run every first step once against production. A first step that errors at 3 a.m. is worse than none.

## 6. Retries and timeouts

Retry a step only if it is safe to run twice (**rerun-safely**), and only for a failure that can go away by itself. A deterministic failure fails again, spends bytes again, and delays the alert.

| failure | example | retry |
| --- | --- | --- |
| transient service error | BigQuery `backendError`, `internalError`, `rateLimitExceeded`, `jobRateLimitExceeded`, a dropped connection | yes: 2 or 3 times, with exponential backoff |
| permission, missing object, bad SQL | `accessDenied`, `notFound`, `invalidQuery` | never: page the owner |
| a limit you set | `bytesBilledLimitExceeded`, `quotaExceeded` from a custom quota | never: the guard worked; the runbook says who may raise it |
| a failing data test or contract | `FAIL 1 unique_...`, a contract error | never: it is the finding |

Bound the whole: retries times the timeout, plus the backoff, must end before the freshness threshold, or the retries eat the time to repair. Set each task's timeout from its history, about twice its slowest normal run, not from a default: dbt-bigquery's job timeout defaults to a day.

- dbt: `dbt retry` reruns only the nodes that failed or were skipped. *Measured*: after the repeated key was removed, `dbt retry` ran `unique_stg_orders_order_id`, `fct_daily_orders`, and the test on it, and did not rebuild `stg_orders`, which had passed.
- dbt-bigquery: `job_retries` (default 1) and `job_execution_timeout_seconds` in the profile. What the adapter retries and what ran is in [bigquery.md](references/bigquery.md).
- Airflow: `retries`, `retry_delay`, `retry_exponential_backoff`, and `execution_timeout` on each task ([tasks](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html)). Not run here.

Order the run by data, not by clock offsets: the loader, then the freshness gate, then the build, then the watch, each starting when the one before succeeded. Two schedules twenty minutes apart build yesterday's data on the day the loader runs late. Test the DAG the way the scheduler documents ([Airflow best practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)); no DAG test ran here.

## 7. Cost guards on a schedule

**cost-check** prices one query. A pipeline also needs guards that run without anyone asking:

- **Per query:** `maximum_bytes_billed` in the pipeline's and the watch's profiles.
- **Per day:** [`references/bytes-billed-today.sql`](references/bytes-billed-today.sql) as a ticket check in the watch: the bytes billed today by the pipeline's service account against a daily budget. A custom quota (`QueryUsagePerUserPerDay` for the service account, `QueryUsagePerDay` for the project) is the hard stop behind it.
- **Per month:** a Cloud Billing budget with alert thresholds. A budget alerts and does not stop spending.
- **Storage:** partition expiration on tables whose history readers do not need, a dataset default for scratch datasets, and the stored bytes per table on a schedule.

Commands, permissions, and what ran on BigQuery: [bigquery.md](references/bigquery.md).

## 8. Hand over

The pipeline is ready for production when:

- [ ] the owner is written in dbt, `watch.yml`, and the runbook;
- [ ] the freshness promise is filled in, and `dbt source freshness` matches its threshold;
- [ ] the watch ran once against production and exited 0, and its schedule is written down for the user to create;
- [ ] every alert in `watch.yml` has a runbook section, and every first step ran once against production;
- [ ] every scheduled task has a retry count, a backoff, and a timeout, and their sum fits inside the threshold;
- [ ] the cost guards are set, or listed with who must set them.

A watch that never ran against production is a draft.
