# Runbook: ops-shop

Synthetic pipeline used by dstack's tests. It follows [runbook-format.md](../../runbook-format.md). Every alert the watch prints links to one section below by its name.

## The pipeline

| field | value |
| --- | --- |
| Owner | orders-data@example.com |
| Page route | orders-data on-call rota |
| Ticket route | orders-data team queue |
| Source | `raw.orders`, written every hour by the orders loader; `_loaded_at` is the load time in UTC |
| Source owner | the order system's team (synthetic) |
| Models | `stg_orders` (view), `fct_daily_orders` (table, one row per `order_date`) |
| Readers | the daily orders dashboard, read at 09:00 UTC |
| Schedule | the loader at minute 0 of every hour; `dbt source freshness` then `dbt build --target prod` at minute 20; the watch at minute 40 |
| Retries | `dbt build`: 2 retries, 10 and 20 minutes apart, then stop; the loader retries itself; the watch does not retry |
| Timeout | `dbt build`: 30 minutes; each watch check: 300 seconds |

## The freshness promise

| field | value |
| --- | --- |
| What is measured | minutes from the newest `_loaded_at` in `raw.orders` to now, by the watch check `raw_orders__age` |
| How often | every hour, at minute 40 |
| Threshold | 180 minutes |
| A miss | one hourly measurement above the threshold, or a measurement that could not run |
| Objective | at most 7 missed measurements in 30 days (99% of 720) |
| When the objective is spent | the owner stops feature work on the pipeline until the cause of the misses is fixed |
| Who is told | a miss pages the on-call rota; the dashboard's readers are told when a miss lasts past 08:30 UTC |
| dbt freshness | `warn_after` 2 hours, `error_after` 3 hours, on `raw.orders` |

## Alerts

### source-stopped

**Severity.** Page. Check `raw_orders__age`: the newest load is older than 180 minutes, or `raw.orders` is empty.

**What it means.** The loader stopped writing. The marts still pass their own checks, because nothing new reached any layer.

**First step.** Find the last hour that loaded and how many rows each recent hour brought:

```sql
select date_trunc('hour', _loaded_at) as load_hour, count(*) as rows_loaded
from {{ source('raw', 'orders') }}
group by 1
order by 1 desc
limit 6
```

Run it with `dbt show --target prod --inline "<the query>" --limit -1`. It only reads.

**Then.** If the loader's last run failed, rerun it; the load writes each hour once, so a rerun is safe. If the loader ran and wrote nothing, the order system sent nothing: ask its team. If the loader is not scheduled at all, restore the schedule. After the next load, run `dbt source freshness` and the watch again.

**Do not.** Run `dbt build` to clear the alert. It rebuilds the same stale rows and the alert stays.

**Resolved when.** `raw_orders__age` passes and `dbt source freshness` exits 0. Tell the dashboard's readers if they were told of the miss.

### duplicate-orders

**Severity.** Page. Check `stg_orders__grain`: an `order_id` appears more than once, or is null.

**What it means.** Revenue is counted twice for the repeated orders in every reader. The `unique` test in `dbt build` fails too, and the build skips `fct_daily_orders`, so the mart keeps the last good day.

**First step.** List the repeated keys and when each copy loaded:

```sql
select order_id, count(*) as copies, min(_loaded_at) as first_loaded, max(_loaded_at) as last_loaded
from {{ ref('stg_orders') }}
group by order_id
having count(*) > 1
order by copies desc
limit 20
```

**Then.** Copies with different load times mean a file was loaded twice: remove the later load in `raw.orders` with the loader's own tooling, then rerun with `dbt retry`, which reruns only the failed test and the skipped models.

**Do not.** Add `distinct` to the model to make the test pass. It hides the next double load.

**Resolved when.** `stg_orders__grain` passes and `dbt build` exits 0.

### mart-behind

**Severity.** Page. Check `fct_daily_orders__freshness`: the mart's newest day is not the staging layer's newest day, or holds a different amount.

**What it means.** The source is loading, but `fct_daily_orders` was not rebuilt, or was rebuilt before the last load.

**First step.** Compare the newest day on both sides:

```sql
select 'stg_orders' as layer, max(order_date) as newest_day from {{ ref('stg_orders') }}
union all
select 'fct_daily_orders', max(order_date) from {{ ref('fct_daily_orders') }}
```

**Then.** Read the last `dbt build` log in the scheduler. If it failed, the failure is the incident: follow the alert for its test. If it did not run, run it once with `dbt build --target prod`.

**Do not.** Rebuild `fct_daily_orders` alone with `--select`: a skipped upstream test then stays unrun.

**Resolved when.** `fct_daily_orders__freshness` passes.

### volume-out-of-band

**Severity.** Ticket. Check `fct_daily_orders__volume`: yesterday's order count is below half or above one and a half times the average of the seven days before it.

**What it means.** A partial load, a doubled load, or a real change in orders. The grain check and every dbt test still pass on a partial load.

**First step.** Count yesterday's rows per load hour against the same weekday a week earlier:

```sql
select cast(_loaded_at as date) as load_day, extract(hour from _loaded_at) as load_hour, count(*) as rows_loaded
from {{ source('raw', 'orders') }}
where cast(ordered_at as date) in (current_date - 1, current_date - 8)
group by 1, 2
order by 1, 2
```

**Then.** Missing hours point to the loader: reload them. Every hour short points to the order system: ask its team. Doubled hours point to a file loaded twice: see duplicate-orders. A real change in orders is not an incident: say so on the ticket and close it.

**Do not.** Widen `min_ratio` or `max_ratio` to close the ticket. Change them only with the owner, and write why in the check's feature file.

**Resolved when.** The rows are reloaded and the check passes, or the ticket records why the count is real.

### amount-out-of-range

**Severity.** Ticket. Check `stg_orders__amount_range`: an `amount` is below 0 or above 10000.

**What it means.** A value no order can have reached the marts, and revenue is off by it.

**First step.** List the rows outside the range:

```sql
select order_id, amount, ordered_at, _loaded_at
from {{ ref('stg_orders') }}
where amount < 0 or amount > 10000
order by _loaded_at desc
limit 20
```

**Then.** Ask the order system's team whether the value is a refund or an error. A refund means the model is missing a rule: hand it to test-first-data. An error is fixed at the source and reloaded.

**Do not.** Filter the rows out in the model without the owner's decision.

**Resolved when.** The check passes, or the range is changed with the owner's decision written down.

### watch-broken

**Severity.** Page. A check could not run: `dbt show` failed, timed out, or returned no rows.

**What it means.** Nobody is watching the pipeline until it is fixed. Treat it as a miss of the freshness promise.

**First step.** Read the error the watch printed and the check's evidence file named in its last line, then run `dbt debug --target prod` to see whether the connection works.

**Then.** A renamed or dropped table is a schema change: find who made it, and fix the check or the table. A connection or permission error goes to whoever owns the watch's credentials. A timeout means a check scans too much: price it with cost-check.

**Do not.** Remove the check from `watch.yml` to clear the alert.

**Resolved when.** The watch runs every check and exits 0, 1, or 2.
