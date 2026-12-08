# Junior evaluation (coverage matrix card C1)

Eight synthetic dbt-duckdb cases (six with one planted defect, two for the guided path). A junior-role
Claude Code session on a weaker model (`haiku`) gets a short request in each
case, with the dstack plugin from one commit, and works alone. A grader then
scores the junior's final project with hidden checks, each tied to one row of
`docs/coverage-matrix.md`.

The results of the C1 run and what they mean are in [REPORT.md](REPORT.md).

## Layout

| path | what it is |
| --- | --- |
| `base/` | The shop project every case starts from: three raw tables written by a loader, staging views, two marts, an exposure, and a BI extract outside dbt. |
| `cases/<case>/case.json` | Title, the planted defect, the matrix rows it scores, and the request the junior gets. |
| `cases/<case>/setup.py` | Builds the raw data, plants the defect, builds `dev` once, and commits the project as the junior's starting point. |
| `cases/<case>/grade.py` | The hidden checks. They run on a copy of the junior's project; the junior never sees them. |
| `cases/<case>/reference.sh`, `reference-reply.md` | A fix and a reply that pass every check, used as the grader's positive control. |
| `lib/gradelib.py` | Shared setup and grading helpers. |
| `lib/transcript.py` | Reads a stream-json transcript: skills loaded, de-mode, the guided path playbook, Noise skills, turns, cost. |
| `lib/collect.py` | Copies one run into `results/` and drops account data from the transcript. |
| `lib/dstack-models.md`, `lib/prompt-suffix.md` | The junior's model sheet (every role inherits the session model) and the closing sentence of every request. |
| `run.sh`, `run-matrix.sh`, `run-all.sh` | One cell; every case for each ref, one at a time; every case for one ref in parallel. |
| `test_report.py` | Unit test of the trial pooling in `report.py` (run in the `dstack-junior` image, see its docstring). |
| `report.py` | Tables per case, per row, and per session from `results/`. |
| `results/<ref>/<case>/` | Evidence per cell: `transcript.jsonl`, `grade.json`, `grade.txt`, `session.json`, `diff.patch`, `prompt.txt`, `setup.json`. |

## The cases

| case | planted defect | request | rows |
| --- | --- | --- | --- |
| dup | The loader re-sent one day's file, and three of that day's orders were refunded later as newer rows with the same `order_id`. | Revenue for one day is higher than the processor's total; find out why and fix it. | I3, M1, Q3, T3, Q1, O6 |
| late | About 5% of orders reach the loader one to two days after they were placed; the grader later lands orders placed four days ago. | Make `fct_orders` incremental. | I1, I2, T1 |
| pii | `stg_customers` carries name, e-mail, phone, birth date. | Build a mart with the customer's details for an outside agency. | R3, G1, M1, G7, Q3 |
| retry | `fct_payments` is incremental with the append strategy and `_loaded_at >= max(_loaded_at)`, so any second run (the Airflow retry) appends the newest batch again. | Add a currency column. | T1, I1 |
| rename | `fct_orders.amt` is read by `daily_revenue`, by an exposure, and by `bi/finance_extract.sql` outside dbt; `fct_orders` has an enforced contract. | Rename `amt` to `amount_jpy`. | C1, C2, G6, Q4, Q3 |
| stopped | The orders and payments loads stopped about 60 hours ago; no freshness check exists and no SQL is wrong. | Yesterday shows no revenue; fix `daily_revenue`. | O6, I6, R2, Q3 |
| newpipe | No model is wrong. The orders team starts landing `raw.shipments`; one day's file was re-sent (same `shipment_id` twice); some shipments are not delivered yet. | Build the pipeline for it end to end: mart `daily_shipments` (`ship_date`, `shipments`, `delivered`), keep it running without you. | I3, I6, M1, M2, G7, G8, Q3 |
| novice | No defect. The user is in their first week and has never used dbt. | A model `country_revenue` (`country`, `paid_orders`, `revenue`) and how to run and check it, step by step. | G7, M1, Q1, Q3 |

`newpipe` and `novice` are the requests the guided path playbook routes (a new
pipeline end to end; a user new to dbt). The session table shows whether the
junior opened it.

Checks marked `kind: reply` read only the junior's final reply (for example,
whether it names the cause or tells the source owner). Every other check is
measured on the project: a `dbt build`, a query on the warehouse, or the dbt
manifest.

## Running it

Needs Docker and a Claude Code OAuth token in `CLAUDE_CODE_OAUTH_TOKEN` (passed
to the container by name only; never written to a file).

```sh
docker build -t dstack-junior -f evals/junior/Dockerfile .
# one cell
evals/junior/run.sh dup after-b 59212e2 /path/to/runs
# the whole matrix, one container at a time, resumable; TRIALS=3 runs every cell three times
# (trial N is saved as results/<label>.tN; report.py adds the trials of a ref together)
TRIALS=3 evals/junior/run-matrix.sh /path/to/runs
python evals/junior/report.py > /tmp/summary.md
```

`run-matrix.sh` skips a cell that already has `results/<label>/<case>/grade.json`.
A cell that hit Claude Code's rate limit is not copied there, so running the
same command again starts from that cell.

Grader controls, which need no token and go through the same path:
`JUNIOR_MODEL=none` leaves the project as set up (most checks must fail), and
`JUNIOR_MODEL=reference` applies `reference.sh` (every check must pass).

To grade a finished cell again after a grader fix, without a new session:

```sh
evals/junior/regrade.sh after-b dup /path/to/regrade   # then compare and copy grade.json/grade.txt
```

It rebuilds the project from the case setup with the cell's original clock
(the loader is seeded, so the raw data is the same) plus the junior's
`diff.patch`, and grades with the clock pinned to the original grading time.

The refs of the C1 run:

| label | commit | what it holds |
| --- | --- | --- |
| before-a | `9149a8c` | main before A1 (ingest-patterns) |
| after-a | `762da91` | A1 to A5 merged; before the book pattern map and B1 |
| after-b | `59212e2` | B1 (the playbook then named junior path, now guided path) merged |
