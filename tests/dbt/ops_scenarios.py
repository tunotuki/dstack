"""Run pipeline-ops' example watch on a synthetic pipeline that breaks.

The ops-shop fixture is a dbt-duckdb project whose prod target is one DuckDB
file. The script loads raw.orders hour by hour for nine days, as a loader
would, builds the models, and then breaks the pipeline the ways production
breaks it, asserting what each check, dbt command, and the runbook say:

  healthy        dbt source freshness passes and every watch check passes
  severity       a warn test exits 0 and stores its failing rows; an error
                 test exits 1 and dbt build skips the model downstream of it;
                 dbt retry reruns only what failed or was skipped
  source stops   no load for five hours: dbt source freshness errors, the
                 age check pages source-stopped with the owner and the runbook
                 section, the layer freshness check still passes, and the
                 runbook's first step names the last hour that loaded
  partial load   yesterday stops loading at 10:00: every dbt test and the grain,
                 freshness, and range checks pass; the volume check opens a
                 ticket
  doubled load   yesterday loaded twice under new ids: the volume check
                 opens a ticket
  bad value      a negative amount: the range check opens a ticket
  broken watch   the source table is renamed: the watch exits 3 and pages
                 watch-broken instead of passing

Run inside the image built from tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/ops_scenarios.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests/fixtures/ops-shop"
SKILLS = REPO / "plugins/dstack/skills"
OPS = SKILLS / "pipeline-ops"
EXAMPLE = OPS / "references/example/ops-shop"
TEMPLATES = SKILLS / "quality-watch/references/checks"
WORK = Path(tempfile.mkdtemp(prefix="ops-"))
os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

failures = []
skill_text = (OPS / "SKILL.md").read_text()
runbook_text = (EXAMPLE / "RUNBOOK.md").read_text()
quality_text = (SKILLS / "quality-watch/SKILL.md").read_text()

# Each example check is a quality-watch template with only its placeholders
# filled. These are the values; the script refills the templates and compares.
NOW_UTC = "cast(now() at time zone 'UTC' as timestamp)"
FILLED = {
    "raw_orders__age": ("age.sql", {
        "newest": "select\n    max(_loaded_at) as newest_at,\n    date_diff('minute', max(_loaded_at), "
        + NOW_UTC + ") as age_minutes\n  from {{ source('raw', 'orders') }}",
        "max_age_minutes": "180"}),
    "stg_orders__grain": ("grain.sql", {"table": "{{ ref('stg_orders') }}", "key": "order_id"}),
    "fct_daily_orders__freshness": ("freshness.sql", {
        "source": "select order_date as period, amount\n  from {{ ref('stg_orders') }}",
        "target": "select order_date as period, revenue as amount\n  from {{ ref('fct_daily_orders') }}",
        "tolerance": "0"}),
    "fct_daily_orders__volume": ("volume.sql", {
        "counts": "select order_date as period, orders as row_count\n  from {{ ref('fct_daily_orders') }}",
        "period": "cast(" + NOW_UTC + " as date) - 1",
        "baseline_periods": "7", "min_ratio": "0.5", "max_ratio": "1.5"}),
    "stg_orders__amount_range": ("accepted-range.sql", {
        "values": "select amount as value\n  from {{ ref('stg_orders') }}",
        "low": "0", "high": "10000", "max_bad_rows": "0"}),
}


def step(title):
    print(f"\n=== {title}", flush=True)


def check(condition, message):
    print(f"  {'ok' if condition else 'FAIL'}: {message}", flush=True)
    if not condition:
        failures.append(message)


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


def says(*snippets, doc=skill_text):
    return all(flat(s) in flat(doc) for s in snippets)


def fill(template, values):
    sql = (TEMPLATES / template).read_text()
    for key, value in values.items():
        assert "{{" + key + "}}" in sql, (template, key)
        sql = sql.replace("{{" + key + "}}", value)
    assert not re.search(r"\{\{\w+\}\}", sql), template
    return sql


def runbook_section(alert):
    """The text under the runbook heading for one alert, up to the next heading of that level."""
    match = re.search(rf"^### {re.escape(alert)}\n(.*?)(?=^### |^## |\Z)", runbook_text, re.S | re.M)
    return match.group(1) if match else ""


def first_step_sql(alert):
    section = runbook_section(alert)
    first = section.split("**First step.**", 1)[-1] if "**First step.**" in section else ""
    blocks = re.findall(r"```sql\n(.*?)```", first, re.S)
    return blocks[0] if blocks else None


# The fixture's clock: the newest load is at the start of the current hour,
# and nine days of hourly loads come before it. Two orders per hour, so a
# complete day holds 48.
NOW = datetime.now(timezone.utc).replace(tzinfo=None)
HOUR = NOW.replace(minute=0, second=0, microsecond=0)
DAYS = 9


class Project:
    def __init__(self):
        self.root = WORK / "ops-shop"
        shutil.copytree(FIXTURE, self.root)
        self.skill = self.root / ".claude/skills/verify-ops-shop"
        shutil.copytree(EXAMPLE, self.skill)
        self.db = self.root / "prod.duckdb"
        self.env = {**os.environ, "DBT_PROFILES_DIR": str(self.root), "OPS_DB": str(self.db),
                    "WATCH_PROJECT_DIR": str(self.root)}
        with duckdb.connect(str(self.db)) as con:
            con.execute("create schema raw")
            con.execute("create table raw.orders (order_id varchar, customer_id varchar, amount integer,"
                        " ordered_at timestamp, _loaded_at timestamp)")

    def dbt(self, *args):
        result = subprocess.run(["dbt", "--no-use-colors", *args], cwd=self.root, env=self.env,
                                capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr

    def watch(self, *checks):
        result = subprocess.run([sys.executable, str(self.skill / "scripts/watch.py"), *checks], cwd=self.root,
                                env=self.env, capture_output=True, text=True)
        output = result.stdout + result.stderr
        print("  | " + "\n  | ".join(output.strip().splitlines()), flush=True)
        return result.returncode, output

    def show(self, sql):
        code, output = self.dbt("show", "--inline", sql, "--output", "json", "--limit", "-1", "--quiet")
        if code != 0:
            return None, output
        document, _ = json.JSONDecoder().raw_decode(output[output.index("{"):])
        return document["show"], output

    def execute(self, sql, params=None):
        with duckdb.connect(str(self.db)) as con:
            con.execute(sql, params or [])

    def query(self, sql):
        with duckdb.connect(str(self.db), read_only=True) as con:
            cursor = con.execute(sql)
            names = [d[0] for d in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]

    def load_hours(self, start, hours, prefix="o"):
        rows = []
        for h in range(hours):
            at = start + timedelta(hours=h)
            for n in range(2):
                rows.append((f"{prefix}{at:%Y%m%d%H}{n}", f"c{(h + n) % 17}", 20 + (h * 7 + n * 13) % 180,
                             at - timedelta(minutes=30), at))
        with duckdb.connect(str(self.db)) as con:
            con.executemany("insert into raw.orders values (?, ?, ?, ?, ?)", rows)


def alert_lines(output):
    return [line for line in output.splitlines() if line.startswith("ALERT ")]


def main():
    step("the example checks are the quality-watch templates with only placeholders filled")
    for name, (template, values) in FILLED.items():
        shipped = (EXAMPLE / "checks" / f"{name}.sql").read_text()
        check(shipped == fill(template, values), f"checks/{name}.sql equals {template} filled")
    listed = [c["check"] for c in __import__("yaml").safe_load((EXAMPLE / "watch.yml").read_text())["checks"]]
    check(sorted(listed) == sorted(FILLED), f"watch.yml lists every example check: {listed}")
    for alert in ("source-stopped", "duplicate-orders", "mart-behind", "volume-out-of-band",
                  "amount-out-of-range", "watch-broken"):
        section = runbook_section(alert)
        check(bool(section) and "**First step.**" in section, f"RUNBOOK.md has a section for {alert} with a first step")

    project = Project()
    start = HOUR - timedelta(days=DAYS) + timedelta(hours=1)
    project.load_hours(start, DAYS * 24)

    step("healthy: freshness passes, the build passes, every watch check passes")
    code, output = project.dbt("source", "freshness")
    check(code == 0 and "PASS freshness of raw.orders" in output, f"dbt source freshness exits 0 (exit {code})")
    code, output = project.dbt("build")
    check(code == 0, f"dbt build exits 0 (exit {code})")
    code, output = project.watch()
    check(code == 0 and not alert_lines(output), f"watch exits 0 with no alert (exit {code})")

    step("severity: warn exits 0 and stores the rows, error exits 1 and skips the children")
    project.execute("insert into raw.orders values ('w1', null, 50, ?, ?)", [HOUR, HOUR])
    code, output = project.dbt("build")
    warn = [line for line in output.splitlines() if "WARN 1 not_null_stg_orders_customer_id" in line]
    check(code == 0 and bool(warn), f"a failing warn test: dbt build exits 0 and prints WARN 1 (exit {code})")
    stored = project.query("select count(*) as n from prod_dbt_test__audit.not_null_stg_orders_customer_id")
    check(stored == [{"n": 1}], f"store_failures keeps the failing row: {stored}")
    check(says("A failing `warn` test exits 0 and prints `WARN 1`", "`store_failures: true` keeps the failing rows"),
          "the skill states the warn behavior")
    project.execute("delete from raw.orders where order_id = 'w1'")
    dup = project.query("select order_id from raw.orders order by _loaded_at desc limit 1")[0]["order_id"]
    project.execute("insert into raw.orders select * from raw.orders where order_id = ?", [dup])
    code, output = project.dbt("build")
    skipped = "SKIP relation prod.fct_daily_orders" in output or re.search(r"SKIP.*fct_daily_orders", output)
    check(code == 1 and "FAIL 1 unique_stg_orders_order_id" in output,
          f"a failing error test: dbt build exits 1 with FAIL 1 (exit {code})")
    check(bool(skipped), "dbt build skips fct_daily_orders, downstream of the failed test")
    check(says("An `error` test exits 1, and `dbt build` skips every node downstream of it"),
          "the skill states the error behavior")

    step("dbt retry reruns only the failed and skipped nodes")
    project.execute("delete from raw.orders where order_id = ? and rowid = (select max(rowid) from raw.orders"
                    " where order_id = ?)", [dup, dup])
    code, output = project.dbt("retry")
    results = json.loads((project.root / "target/run_results.json").read_text())["results"]
    rerun = sorted(r["unique_id"].split(".")[-1] if r["unique_id"].startswith("model") else r["unique_id"].split(".")[2]
                   for r in results)
    print(f"  retried: {rerun}", flush=True)
    check(code == 0, f"dbt retry exits 0 after the fix (exit {code})")
    check("stg_orders" not in rerun and "fct_daily_orders" in rerun,
          "dbt retry did not rebuild stg_orders, which passed, and built fct_daily_orders, which was skipped")
    check(says("`dbt retry` reruns only the nodes that failed or were skipped"), "the skill states the retry behavior")

    step("source stops: five hours with no load")
    project.execute("update raw.orders set _loaded_at = _loaded_at - interval 5 hour,"
                    " ordered_at = ordered_at - interval 5 hour")
    code, output = project.dbt("source", "freshness")
    check(code == 1 and "ERROR STALE freshness of raw.orders" in output,
          f"dbt source freshness exits 1 with ERROR STALE (exit {code})")
    code, output = project.dbt("build")
    check(code == 0, f"dbt build still exits 0 on the stale source (exit {code})")
    code, output = project.watch()
    alerts = alert_lines(output)
    check(code == 2, f"watch exits 2, a page (exit {code})")
    check(len(alerts) == 1 and alerts[0].startswith("ALERT page source-stopped "), f"one alert, source-stopped: {alerts}")
    check(bool(alerts) and "owner=orders-data@example.com" in alerts[0] and "runbook=RUNBOOK.md#source-stopped" in alerts[0],
          "the alert names the owner and the runbook section")
    evidence = sorted((project.root / ".watch/evidence").iterdir())[-1]
    layer = json.loads((evidence / "fct_daily_orders__freshness.json").read_text())
    check(layer["status"] == "ok", "the layer freshness check passed while the source was stopped")
    age = json.loads((evidence / "raw_orders__age.json").read_text())["rows"][0]
    print(f"  age row: {age}", flush=True)
    stopped_at = HOUR - timedelta(hours=5)
    expected = (datetime.now(timezone.utc).replace(tzinfo=None) - stopped_at).total_seconds() / 60
    check(str(age["newest_at"]).replace("T", " ").startswith(stopped_at.isoformat(sep=" ")[:16])
          and expected - 3 <= age["age_minutes"] <= expected + 1,
          f"newest_at is the last load, {stopped_at}, and age_minutes {age['age_minutes']} is its age, about {expected:.0f}")
    sql = first_step_sql("source-stopped")
    check(sql is not None, "the source-stopped section's first step holds a sql block")
    rows, out = project.show(sql) if sql else (None, "")
    print(f"  first step returned: {rows}", flush=True)
    newest_hour = (HOUR - timedelta(hours=5)).isoformat(sep=" ")
    check(bool(rows) and str(rows[0]["load_hour"]).replace("T", " ").startswith(newest_hour[:16]),
          f"the first step names the last hour that loaded, {newest_hour}")
    check(says("A freshness check between two layers still passes when neither layer receives rows"),
          "the skill states that the layer check passes on a stopped source")
    project.execute("update raw.orders set _loaded_at = _loaded_at + interval 5 hour,"
                    " ordered_at = ordered_at + interval 5 hour")

    step("partial load: the loader failed yesterday from 10:00 and nobody reran it")
    yesterday = (HOUR - timedelta(days=1)).date()
    project.execute("create table raw.orders_backup as select * from raw.orders")
    project.execute("delete from raw.orders where cast(_loaded_at as date) = ? and extract(hour from _loaded_at) >= 10",
                    [yesterday])
    code, output = project.dbt("build")
    check(code == 0 and "WARN" not in output.replace("WARN=0", ""), f"dbt build passes every test (exit {code})")
    code, output = project.watch()
    alerts = alert_lines(output)
    check(code == 1, f"watch exits 1, a ticket (exit {code})")
    check(len(alerts) == 1 and alerts[0].startswith("ALERT ticket volume-out-of-band "), f"one alert, volume: {alerts}")

    step("doubled load: yesterday loaded twice under new ids")
    project.execute("delete from raw.orders")
    project.execute("insert into raw.orders select * from raw.orders_backup")
    project.execute("insert into raw.orders select 'r' || order_id, customer_id, amount, ordered_at, _loaded_at"
                    " from raw.orders where cast(ordered_at as date) = ?", [yesterday])
    project.dbt("build")
    code, output = project.watch("fct_daily_orders__volume", "stg_orders__grain")
    alerts = alert_lines(output)
    check(code == 1 and len(alerts) == 1 and "volume-out-of-band" in alerts[0],
          f"the volume check opens a ticket and the grain check passes (exit {code})")

    step("bad value: a negative amount")
    project.execute("delete from raw.orders")
    project.execute("insert into raw.orders select * from raw.orders_backup")
    project.execute("update raw.orders set amount = -500 where order_id = (select min(order_id) from raw.orders)")
    project.dbt("build")
    code, output = project.watch()
    alerts = alert_lines(output)
    check(code == 1 and len(alerts) == 1 and alerts[0].startswith("ALERT ticket amount-out-of-range "),
          f"the range check opens a ticket (exit {code}): {alerts}")

    step("broken watch: the source table is gone")
    project.execute("alter table raw.orders rename to orders_moved")
    code, output = project.watch("raw_orders__age")
    alerts = alert_lines(output)
    check(code == 3 and len(alerts) == 1 and alerts[0].startswith("ALERT page watch-broken "),
          f"watch exits 3 and pages watch-broken (exit {code})")
    check(says("A check that cannot run pages `watch-broken`"), "the skill states the broken-watch rule")

    step("the quality-watch skill points at the watch")
    check(says("## 8. Watch production", doc=quality_text), "quality-watch has the Watch production section")

    if failures:
        print(f"\n{len(failures)} failed:", *failures, sep="\n  ")
        return 1
    print("\nall ops scenarios passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
