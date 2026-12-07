---
name: verify-dbt-shop
description: "Build the dbt-shop pipeline (dbt Core on DuckDB) into a scratch database and prove its marts with numbers: grain, null rates, reconciliation from staging to fct_orders to fct_daily_revenue, and the newest day's content. Use after changing a dbt-shop model, seed, or test, before calling the change done, or when a dbt-shop number looks wrong."
---

# Verify dbt-shop

dbt-shop turns two seeds (`raw_orders`, `raw_order_lines`) into staging views and two mart tables, `fct_orders` (one row per order) and `fct_daily_revenue` (one row per order date with a completed order). The dashboard exposure `daily_revenue_dashboard` reads `fct_daily_revenue`. Amounts are integer minor units.

Every step goes through one helper, run from any directory with the project's dbt on `PATH`. Each command is self-contained, so each can run in its own shell.

## Launch

```shell
python .claude/skills/verify-dbt-shop/scripts/verify.py launch
```

Before anything else it checks that `profiles.yml` still routes the database path through `DBT_SHOP_DB`, and it refuses to start when that check fails, so dbt never opens a connection outside the scratch file. It also refuses to start when `.verify/scratch/` exists, because that means another run is in progress or a run was not cleaned up. It then builds every seed, model, and data test with `dbt build --target dev` into `.verify/scratch/shop.duckdb`, by setting `DBT_SHOP_DB`, which `profiles.yml` reads. dbt's `target/` and `logs/` go to `.verify/scratch/` too, so the run leaves the project's own `target/` alone. Ready means `launch: ok`, printed only after dbt exits 0. The seeds are the data, so an empty scratch file reaches a usable state with no other setup.

## Doctor

```shell
python .claude/skills/verify-dbt-shop/scripts/verify.py doctor
```

It reads and checks, and writes nothing but `doctor.txt` to the evidence directory. It confirms that `profiles.yml` still routes the database path through `DBT_SHOP_DB`, that `dbt debug --connection` connects, that the `dev` target resolves to the scratch file and to no other path, and that both marts exist in the scratch file's `dev` schema. It records `dbt --version`. Run it before the first drive and again after any drive that fails in a way the check output does not explain.

## Drive

```shell
python .claude/skills/verify-dbt-shop/scripts/verify.py drive fct_orders
python .claude/skills/verify-dbt-shop/scripts/verify.py drive
```

`drive <feature>` runs that feature's checks, and `drive` with no argument runs all of them. Each check is a file `checks/<feature>__<check>.sql`, run through `dbt show --inline --output json --limit -1`, so `ref()` resolves to the scratch build. Every check returns rows with an `ok` column. A check passes when it returns at least one row and every `ok` is 1. Drive exits 1 when any check fails. The features and their checks are in [features/README.md](features/README.md).

## Evidence

Evidence goes to `.verify/evidence/<run>/`, where `<run>` is the UTC time launch started. It holds `launch.log` (dbt's build output), `doctor.txt`, one `<check>.json` per check with the rows it returned, and `summary.json` with the failed checks. The rows are the proof: row counts, null keys, repeated keys, null rates, both totals of each reconciliation with their gap, and the newest day on both sides with its amount. A green `dbt build` is not proof, because the fixture's `fct_orders` passes its `unique` test with wrong totals. Quote the check rows in the report, not the build status.

## Cleanup

```shell
python .claude/skills/verify-dbt-shop/scripts/verify.py cleanup
```

It deletes `.verify/scratch/` and nothing else, then confirms that `.verify/evidence/<run>/` still exists. It stops no process, because every dbt command it ran had exited. Run it after every run, failed runs included. Keep `.verify/` out of version control: add `.verify/` to the project's `.gitignore` before the first run, so `git status` stays clean.

## Helpers

`scripts/verify.py` is the only helper. Its four commands are shown above. Running it with no argument prints its usage. The check files are quality-watch's templates with the placeholders filled, unedited otherwise.
