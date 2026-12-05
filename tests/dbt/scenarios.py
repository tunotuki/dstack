"""Run dstack's data skills from failure to success on the dbt-shop fixture.

Each scenario does what its skill tells an agent to do, on dbt Core with the
DuckDB adapter, and asserts the failing output before the passing one:

  test-first-data  the unit test fails on the fan-out bug with the predicted
                   diff, then passes after the fix
  lineage-impact   dbt selectors list every downstream reader, and the shipped
                   comparison SQL proves the fix moves only multi-line orders
  schema-diff      a breaking change is caught by the shipped diff SQL and by
                   dbt's contract check, and the expand step passes both
  cost-check       the shipped comparison SQL runs on DuckDB (no bytes to
                   measure here: DuckDB has no dry run)
  quality-watch    the generated verify-dbt-shop skill runs its own commands,
                   fails on the fan-out, passes after the fix, keeps evidence
  sql-unslop       same-result.sql passes the worked rewrite and fails two
                   rewrites that change the result
  incident-triage  layer-bisect.sql names the first diverging layer
  sql-reviewer     the agent's proof queries find the fan-out

Run inside the image built from tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/scenarios.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests/fixtures/dbt-shop"
SKILLS = REPO / "plugins/dstack/skills"

work = Path(tempfile.mkdtemp(prefix="dbt-shop-"))
project = work / "project"
state = work / "state"
shutil.copytree(FIXTURE, project)
os.environ["DBT_PROFILES_DIR"] = str(project)
os.environ["DBT_SHOP_DB"] = str(work / "shop.duckdb")
os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

failures = []


def step(title):
    print(f"\n=== {title}", flush=True)


def check(condition, message):
    print(f"  {'ok' if condition else 'FAIL'}: {message}", flush=True)
    if not condition:
        failures.append(message)


def dbt(*args):
    result = subprocess.run(
        ["dbt", "--no-use-colors", *args],
        cwd=project,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr


def excerpt(output, *markers, after=4):
    lines = output.splitlines()
    shown = []
    for i, line in enumerate(lines):
        if any(marker in line for marker in markers):
            shown = lines[i : i + after + 1]
            break
    print("  | " + "\n  | ".join(shown or ["<no matching lines>"]), flush=True)


def use(scenario_file, target_dir="models/marts"):
    shutil.copy(project / "scenarios" / scenario_file, project / target_dir)


def save_state(name):
    (state / name).mkdir(parents=True, exist_ok=True)
    shutil.copy(project / "target/manifest.json", state / name / "manifest.json")


def fill(template_path, **values):
    sql = Path(template_path).read_text()
    for key, value in values.items():
        placeholder = "{{" + key + "}}"
        assert sql.count(placeholder) == 1, f"{template_path} must hold {placeholder} once"
        sql = sql.replace(placeholder, value)
    assert "{{" not in sql, f"unfilled placeholder in {template_path}"
    return sql


def query(sql):
    with duckdb.connect(os.environ["DBT_SHOP_DB"], read_only=True) as con:
        cursor = con.execute(sql)
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def listed(*args):
    code, output = dbt("ls", "-q", *args)
    assert code == 0, output
    return sorted(line.strip() for line in output.splitlines() if line.strip())


# The fixture's fct_orders charges the order's shipping fee once per line.
step("baseline: the buggy model builds green")
code, output = dbt("build", "--target", "base")
check(code == 0, "dbt build of the buggy project exits 0, uniqueness tests included")
save_state("base")

# test-first-data: write the test from the requirement, run it before the fix.
step("test-first-data: the unit test fails before the fix, for the predicted reason")
use("1-test-first/fct_orders_unit.yml")
code, output = dbt("build", "--target", "dev")
excerpt(output, "actual differs from expected", after=3)
check(code == 1, "dbt build exits 1")
check("FAIL 1 fct_orders::fct_orders_charges_shipping_once" in output, "the unit test is the failure")
check("500→1000" in output and "3500→4000" in output, "the diff shows the shipping fee counted twice")
check("SKIP relation dev.fct_orders" in output, "dbt does not build the model behind a failing unit test")
diff_lines = [line.rstrip("\r") for line in output.splitlines() if line.startswith(("@@", "→"))]
shown = (SKILLS / "test-first-data/SKILL.md").read_text()
check(
    len(diff_lines) == 2 and all(f"   {line}\n" in shown for line in diff_lines),
    "test-first-data's worked example quotes the diff dbt printed",
)

step("test-first-data: the unit test passes after the fix")
use("1-test-first/fct_orders.sql")
code, output = dbt("build", "--target", "dev")
excerpt(output, "PASS fct_orders::fct_orders_charges_shipping_once", after=0)
check(code == 0, "dbt build exits 0")
check("PASS fct_orders::fct_orders_charges_shipping_once" in output, "the unit test passes")
save_state("dev")

counts = query(
    "select (select count(*) from base.fct_orders) as base_orders, (select count(*) from dev.fct_orders) as dev_orders,"
    " (select sum(lines_amount) from base.fct_orders) as base_lines, (select sum(lines_amount) from dev.fct_orders) as dev_lines,"
    " (select sum(line_total) from (select quantity * unit_price as line_total from dev.stg_order_lines)) as source_lines"
)[0]
print(f"  reconcile: {counts}")
check(counts["base_orders"] == counts["dev_orders"] == 6, "both builds keep one row per order")
check(counts["dev_lines"] == counts["source_lines"], "line amounts reconcile to the source lines")

# lineage-impact: list the readers, then prove the one safety fact by query.
step("lineage-impact: dbt lists every downstream reader of fct_orders")
downstream = listed("--select", "fct_orders+", "--resource-type", "model", "exposure")
print(f"  {downstream}")
check(
    downstream == ["dbt_shop.marts.fct_daily_revenue", "dbt_shop.marts.fct_orders", "exposure:dbt_shop.daily_revenue_dashboard"],
    "fct_orders+ names the daily revenue model and the dashboard exposure",
)
documented = (SKILLS / "lineage-impact/references/dbt.md").read_text()
check("```\n" + "\n".join(downstream) + "\n```" in documented, "lineage-impact's dbt.md shows the same list")
modified = listed("--select", "state:modified+", "--state", str(state / "base"), "--resource-type", "model", "exposure")
check(modified == downstream, "state:modified+ against the base manifest selects the same readers")

step("lineage-impact: the claim 'nothing downstream changes' fails, the precise claim holds")
compare = SKILLS / "definition-grill/references/compare-definitions.sql"
lowered = "select order_id as metric_key, order_date as period, order_total as amount from {schema}.fct_orders"
classes = query(
    fill(compare, definition_a=lowered.format(schema="base"), definition_b=lowered.format(schema="dev"))
)
print(f"  fct_orders: {classes}")
by_class = {row["difference"]: row for row in classes}
check("amount_differs" in by_class, "the fix changes some order totals, so 'nothing changes' is false")
check(
    by_class["amount_differs"]["row_count"] == 2 and by_class["amount_differs"]["amount_gap"] == 2100,
    "two orders lose 2100 of double-counted shipping in total",
)
compared_sql = fill(compare, definition_a=lowered.format(schema="base"), definition_b=lowered.format(schema="dev"))
head = compared_sql[: compared_sql.rindex("\nselect\n")]
changed = [r["metric_key"] for r in query(head + "\nselect metric_key from compared where difference <> 'same' order by metric_key")]
multi_line = [
    r["order_id"]
    for r in query("select order_id from dev.stg_order_lines group by order_id having count(*) > 1 order by order_id")
]
print(f"  changed orders {changed}, orders with more than one line {multi_line}")
check(changed == multi_line, "the changed orders are exactly the orders with more than one line")
daily = (
    "select cast(order_date as varchar) as metric_key, order_date as period, revenue as amount from {schema}.fct_daily_revenue"
)
daily_classes = {
    r["difference"]: r
    for r in query(fill(compare, definition_a=daily.format(schema="base"), definition_b=daily.format(schema="dev")))
}
print(f"  fct_daily_revenue: {daily_classes}")
check(
    daily_classes["amount_differs"]["row_count"] == 2 and daily_classes["amount_differs"]["amount_gap"] == 2100,
    "the dashboard's model moves by the same 2100 on two days",
)
example = (SKILLS / "lineage-impact/SKILL.md").read_text()
for model, rows in [("fct_orders", by_class), ("fct_daily_revenue", daily_classes)]:
    moved, same = rows["amount_differs"], rows["same"]
    line = (
        f"{model:<18} amount_differs  {moved['row_count']} rows  gap {moved['amount_gap']}"
        f"   same  {same['row_count']} {'row' if same['row_count'] == 1 else 'rows'}"
    )
    check(line in example, f"lineage-impact's worked example shows {model} as measured")

# schema-diff: a breaking change, then the expand step of expand-then-contract.
snapshot = SKILLS / "schema-diff/references/snapshot-duckdb.sql"
diff = SKILLS / "schema-diff/references/schema-diff.sql"


def schema_diff(table):
    narrow = f" and table_name = '{table}'"
    before = fill(snapshot, schema="dev") + narrow
    after = fill(snapshot, schema="change") + narrow
    rows = query(fill(diff, before=before, after=after))
    for row in rows:
        print(f"  {row}")
    return {(r["column_name"], r["change"]): r["impact"] for r in rows}


breaking_error = '{"error": ["UnversionedBreakingChange"]}'

step("schema-diff: a rename and a retype are breaking")
use("2-schema-change/breaking/fct_orders.sql")
use("2-schema-change/breaking/fct_orders.yml")
code, output = dbt(
    "build", "--target", "change", "--select", "state:modified+", "--defer", "--state", str(state / "dev")
)
excerpt(output, "Breaking change to contracted, unversioned model", after=8)
check("Breaking change to contracted, unversioned model fct_orders" in output, "dbt reports the breaking change")
check(code == 0, "by default it is only a warning: dbt build exits 0 and builds the model")
code, output = dbt(
    "build", "--target", "change", "--select", "state:modified+", "--defer", "--state", str(state / "dev"),
    "--warn-error-options", breaking_error,
)
check(code == 2, "with --warn-error-options for UnversionedBreakingChange, dbt build exits 2")
changes = schema_diff("fct_orders")
check(
    changes
    == {
        ("buyer_id", "column_added"): "additive",
        ("customer_id", "column_removed"): "breaks_readers",
        ("order_date", "became_nullable"): "breaks_readers",
        ("order_total", "type_changed"): "breaks_readers",
    },
    "schema-diff names the removed column, the retype, the lost NOT NULL, and the added column",
)

step("schema-diff: the expand step adds buyer_id and breaks nothing")
use("2-schema-change/expand/fct_orders.sql")
use("2-schema-change/expand/fct_orders.yml")
code, output = dbt(
    "build", "--target", "change", "--select", "state:modified+", "--defer", "--state", str(state / "dev"),
    "--warn-error-options", breaking_error,
)
check(code == 0, "dbt build with breaking changes as errors exits 0")
check("Breaking change" not in output, "dbt reports no breaking change")
changes = schema_diff("fct_orders")
check(changes == {("buyer_id", "column_added"): "additive"}, "schema-diff reports only the added column")

# cost-check: DuckDB has no dry run and dbt-duckdb reports no bytes, so only the
# shipped comparison SQL runs here, on rows shaped like BigQuery's job statistics.
step("cost-check: compare-estimate.sql classifies estimates and actuals on DuckDB")
estimate_rows = query(
    fill(
        SKILLS / "cost-check/references/compare-estimate.sql",
        estimates="select * from (values ('steady', 100), ('pruned', 800), ('grew', 100), ('cached', 300), ('skipped', 50),"
        " ('rls', 500), ('undry', null))"
        " as t(label, estimated_bytes)",
        actuals="select * from (values ('steady', 104, 104, false), ('pruned', 90, 90, false), ('grew', 150, 150, false),"
        " ('cached', 0, 0, true), ('adhoc', 40, 40, false), ('rls', null, 10, false), ('undry', 400, 400, false))"
        " as t(label, bytes_processed, bytes_billed, cache_hit)",
        tolerance="0.1",
    )
)
results = {r["label"]: r["result"] for r in estimate_rows}
print(f"  {results}")
check(
    results
    == {
        "adhoc": "not_estimated",
        "cached": "cache_hit",
        "grew": "above_estimate",
        "pruned": "below_estimate",
        "rls": "bytes_unknown",
        "skipped": "not_run",
        "steady": "as_estimated",
        "undry": "bytes_unknown",
    },
    "every class comes out as on SQLite",
)

# quality-watch: copy the generated verify skill into a fresh copy of the
# fixture and run the shell blocks of its own SKILL.md, each in a new shell.
example = SKILLS / "quality-watch/references/example/verify-dbt-shop"
watched = work / "watched"
shutil.copytree(FIXTURE, watched)
shutil.copytree(example, watched / ".claude/skills/verify-dbt-shop")
verify_doc = example.joinpath("SKILL.md").read_text()


def blocks(section):
    body = verify_doc.split(f"\n## {section}\n", 1)[1].split("\n## ", 1)[0]
    found = re.findall(r"```shell\n(.*?)```", body, re.S)
    assert found, f"verify-dbt-shop has no shell block under {section}"
    return found


def run_section(section):
    outputs = []
    commands = [line for block in blocks(section) for line in block.strip().splitlines()]
    for command in commands:
        result = subprocess.run(["bash", "-c", command], cwd=watched, capture_output=True, text=True)
        outputs.append((result.returncode, result.stdout + result.stderr))
        print("  | " + "\n  | ".join((result.stdout + result.stderr).strip().splitlines()[-8:]), flush=True)
    return outputs


def evidence_runs():
    root = watched / ".verify/evidence"
    return sorted(p for p in root.iterdir()) if root.exists() else []


def check_rows(run, check):
    return json.loads((run / f"{check}.json").read_text())


step("quality-watch: the generated verify skill runs as written and fails on the shipped fan-out")
[(code, output)] = run_section("Launch")
check(code == 0 and "launch: ok" in output, "Launch builds the fixture into the scratch database")
[(code, output)] = run_section("Launch")
check(code == 1 and "Run cleanup first" in output, "a second Launch refuses while the scratch database exists")
[(code, output)] = run_section("Doctor")
check(code == 0 and "doctor: ok" in output, "Doctor confirms the target resolves to the scratch database")
(one_code, one_output), (all_code, all_output) = run_section("Drive")
check(one_code == 1 and "3 checks" in one_output, "Drive fct_orders runs the feature's three checks and fails")
check(all_code == 1 and "5 of 6 checks passed" in all_output, "Drive runs all six checks, and five pass")
[first_run] = evidence_runs()
reconcile = check_rows(first_run, "fct_orders__reconcile_to_staging")
print(f"  {reconcile['rows']}")
check(
    not reconcile["ok"] and reconcile["rows"][0]["gap"] == 2100,
    "fct_orders reconciles to staging with a gap of 2100, the shipping fee counted once per line",
)
check(check_rows(first_run, "fct_orders__grain")["ok"], "the grain check passes on the same build, as dbt's unique test does")
for doc in [SKILLS / "quality-watch/SKILL.md", example / "features/fct_orders.md"]:
    check("fails with a gap of 2100" in doc.read_text(), f"{doc.relative_to(SKILLS)} states the measured gap")
[(code, output)] = run_section("Cleanup")
check(code == 0 and not (watched / ".verify/scratch").exists(), "Cleanup removes the scratch directory")
check((first_run / "summary.json").exists(), "the evidence of the failed run survives Cleanup")

step("quality-watch: after the fix every check passes")
shutil.copy(watched / "scenarios/1-test-first/fct_orders.sql", watched / "models/marts")
outputs = run_section("Launch") + run_section("Doctor") + run_section("Drive")
check([code for code, _ in outputs] == [0, 0, 0, 0], "Launch, Doctor, and both Drive commands exit 0")
check("6 of 6 checks passed" in outputs[-1][1], "all six checks pass")
second_run = evidence_runs()[-1]
run_section("Cleanup")
check(
    len(evidence_runs()) == 2 and all((run / "summary.json").exists() for run in evidence_runs()),
    "both runs' evidence survives Cleanup",
)

step("quality-watch: an inner join that drops the order without lines fails by 300")
fixed = (watched / "models/marts/fct_orders.sql").read_text()
check("left join order_line_totals" in fixed, "the fixed model left-joins its lines")
(watched / "models/marts/fct_orders.sql").write_text(fixed.replace("left join order_line_totals", "inner join order_line_totals"))
run_section("Launch")
run_section("Drive")
inner_run = evidence_runs()[-1]
rows = check_rows(inner_run, "fct_orders__reconcile_to_staging")["rows"]
print(f"  {rows}")
check(rows[0]["gap"] == -300, "reconcile_to_staging reports the dropped order o05 as a gap of -300")
newest = check_rows(inner_run, "fct_daily_revenue__freshness")["rows"][0]
check(
    newest["target_amount_in_newest"] == 1400 and newest["source_amount_in_newest"] == 1700,
    "freshness fails too: the newest day holds 1400 of its 1700",
)
gotchas = (example / "features/fct_orders.md").read_text()
check("a gap of -300" in gotchas and "1400 of the day's 1700" in gotchas, "fct_orders' Gotchas state both measurements")
run_section("Cleanup")

# Every check file is its template with the placeholders filled and nothing else.
for check_file in sorted((example / "checks").glob("*.sql")):
    names = [p.stem for p in (SKILLS / "quality-watch/references/checks").glob("*.sql")]
    matched = []
    for name in names:
        template = (SKILLS / f"quality-watch/references/checks/{name}.sql").read_text()
        pattern = re.escape(template)
        pattern = re.sub(r"\\\{\\\{\w+\\\}\\\}", "(.+?)", pattern)
        if re.fullmatch(pattern, check_file.read_text(), re.S):
            matched.append(name)
    check(len(matched) == 1, f"{check_file.name} is the {matched} template, filled")

# sql-unslop: the worked example's two queries, and two rewrites that change the result.
step("sql-unslop: same-result.sql passes the exists rewrite and fails the two that change the result")
unslop_doc = (SKILLS / "sql-unslop/SKILL.md").read_text()
example_part = unslop_doc.split("\n## Worked example\n", 1)[1]
before_sql, exists_sql = re.findall(r"```sql\n(.*?)```", example_part, re.S)[:2]
same_result = (SKILLS / "sql-unslop/references/same-result.sql").read_text()
variants = [
    ("exists", exists_sql),
    ("inner join, DISTINCT deleted", (FIXTURE / "scenarios/3-sql-unslop/distinct-deleted.sql").read_text()),
    ("left join, keeps o05", (FIXTURE / "scenarios/3-sql-unslop/keeps-orders-without-lines.sql").read_text()),
]
measured_lines = []
for label, after_sql in variants:
    sql = same_result.replace("{{before}}", before_sql).replace("{{after}}", after_sql)
    sql = sql.replace("{{columns}}", "customer_id, shipping")
    [row] = query(sql)
    print(f"  {label}: {row}")
    measured_lines.append(
        f"{label:<32}{row['before_rows']:<13}{row['after_rows']:<12}{row['rows_only_in_before']:<16}"
        f"{row['rows_only_in_after']:<15}{row['ok']}"
    )
oks = [line[-1] for line in measured_lines]
check(oks == ["1", "0", "0"], "only the exists rewrite returns the same rows")
for line in measured_lines:
    check(line in unslop_doc, f"sql-unslop's worked example shows: {line.split('  ')[0]}")

# incident-triage: measure the shipped (buggy) build layer by layer for one day.
step("incident-triage: layer-bisect.sql names fct_orders as the first diverging layer")
day = "date '2026-03-02'"
layers = f"""
  select 1 as step, 'raw' as layer, sum(amount) as amount from (
    select lines.quantity * lines.unit_price as amount
    from base.raw_orders as orders
    inner join base.raw_order_lines as lines on lines.order_id = orders.order_id
    where orders.status = 'completed' and cast(orders.ordered_at as date) = {day}
    union all
    select shipping_fee as amount from base.raw_orders
    where status = 'completed' and cast(ordered_at as date) = {day}
  ) as raw_amounts
  union all
  select 2, 'stg', sum(amount) from (
    select lines.quantity * lines.unit_price as amount
    from base.stg_orders as orders
    inner join base.stg_order_lines as lines on lines.order_id = orders.order_id
    where orders.status = 'completed' and orders.order_date = {day}
    union all
    select shipping_fee as amount from base.stg_orders where status = 'completed' and order_date = {day}
  ) as stg_amounts
  union all
  select 3, 'fct_orders', sum(order_total) from base.fct_orders where status = 'completed' and order_date = {day}
  union all
  select 4, 'fct_daily_revenue', sum(revenue) from base.fct_daily_revenue where order_date = {day}
"""
bisect = query(fill(SKILLS / "incident-triage/references/layer-bisect.sql", layers=layers, tolerance="0"))
triage_doc = (SKILLS / "incident-triage/SKILL.md").read_text()
for row in bisect:
    print(f"  {row}")
    gap = "" if row["gap"] is None else row["gap"]
    diverges = "" if row["previous_layer"] is None else row["diverges"]
    line = f"{row['step']:<6}{row['layer']:<19}{row['amount']:<8}{gap!s:<6}{diverges!s:<10}{row['first_divergence']}"
    check(line.rstrip() in triage_doc, f"incident-triage's worked example shows layer {row['layer']} as measured")
check([r["first_divergence"] for r in bisect] == [0, 0, 1, 0], "the first divergence is at fct_orders")
check(bisect[2]["gap"] == 1600, "fct_orders is 1600 above staging on 2026-03-02")

per_order_stg = f"""select orders.order_id as metric_key, orders.order_date as period,
    coalesce((select sum(lines.quantity * lines.unit_price) from base.stg_order_lines as lines
      where lines.order_id = orders.order_id), 0) + orders.shipping_fee as amount
  from base.stg_orders as orders where orders.status = 'completed' and orders.order_date = {day}"""
per_order_fct = f"""select order_id as metric_key, order_date as period, order_total as amount
  from base.fct_orders where status = 'completed' and order_date = {day}"""
moved = query(fill(compare, definition_a=per_order_fct, definition_b=per_order_stg))
print(f"  {moved}")
by_difference = {r["difference"]: r for r in moved}
check(
    set(by_difference) == {"amount_differs"} and by_difference["amount_differs"]["row_count"] == 1,
    "one completed order on that day moved, and only its amount",
)
check(by_difference["amount_differs"]["amount_gap"] == 1600, "its gap is the 1600 the layers showed")
check("`o04`, with a gap of 1600" in triage_doc, "incident-triage names o04 and its gap")

# sql-reviewer: the agent's proof queries, filled for the shipped fct_orders.
step("sql-reviewer: the fan-out proof finds the order lines that multiply the shipping fee")
reviewer = (REPO / "plugins/dstack/agents/sql-reviewer.md").read_text()
fan_out = re.search(r"\*\*Fan-out:\*\* the join key's rows per key on the many side, `([^`]+)`", reviewer).group(1)
grain = re.search(r"\*\*Broken grain:\*\* the key check, `([^`]+)`", reviewer).group(1)
fan_rows = query(
    fan_out.replace("<key>", "order_id").replace("<right side>", "base.stg_order_lines") + " order by order_id"
)
print(f"  fan-out: {fan_rows}")
check(
    [(r["order_id"], r["count_star()"]) for r in fan_rows] == [("o02", 2), ("o04", 3)],
    "orders o02 and o04 have more than one line, so the join fans them out",
)
grain_row = list(query(grain.replace("<key>", "order_id").replace("<model>", "base.fct_orders"))[0].values())
print(f"  grain: {grain_row}")
check(grain_row == [6, 6, 0], "the key check passes, so the defect is the sum, not the key")

# verify.py: launch checks the profile routing before any connection, and a
# dbt that prints a warning or non-JSON output fails the check instead of raising.
step("quality-watch: verify.py refuses a profile that does not route through DBT_SHOP_DB, and survives odd dbt output")
import importlib.util
import stat

unrouted = work / "unrouted"
shutil.copytree(example, unrouted / ".claude/skills/verify-dbt-shop")
(unrouted / "profiles.yml").write_text(
    "dbt_shop:\n  target: dev\n  outputs:\n    dev:\n      type: duckdb\n      path: hardcoded.duckdb\n"
)
result = subprocess.run(
    [sys.executable, str(unrouted / ".claude/skills/verify-dbt-shop/scripts/verify.py"), "launch"],
    cwd=unrouted, capture_output=True, text=True,
)
check(
    result.returncode == 1 and "no longer reads DBT_SHOP_DB" in result.stdout,
    "launch fails on a profile that does not read DBT_SHOP_DB",
)
check(
    not (unrouted / ".verify").exists() and not (unrouted / "hardcoded.duckdb").exists(),
    "launch made no scratch directory and opened no database before refusing",
)

fake_bin = work / "fake-bin"
fake_bin.mkdir()
spec = importlib.util.spec_from_file_location("verify_under_test", example / "scripts/verify.py")
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)
for name, body, expected in [
    ("noisy-stderr", "echo 'warning: deprecated' >&2\necho '{\"show\": [{\"ok\": 1}]}'", [{"ok": 1}]),
    ("not-json", "echo 'no json here'", None),
    ("no-show-key", "echo '{\"other\": 1}'", None),
    ("bad-json", "echo '{not json'", None),
]:
    script = fake_bin / "dbt"
    script.write_text("#!/bin/sh\n" + body + "\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    saved_path = os.environ["PATH"]
    os.environ["PATH"] = f"{fake_bin}{os.pathsep}{saved_path}"
    try:
        rows, _ = verify.show("select 1")
    except Exception as error:
        rows = f"raised {error!r}"
    finally:
        os.environ["PATH"] = saved_path
    check(rows == expected, f"show handles dbt output '{name}' (got {rows!r})")

print()
if failures:
    print(f"{len(failures)} check(s) failed:")
    for failure in failures:
        print(f"  - {failure}")
    sys.exit(1)
print("all scenarios passed")
shutil.rmtree(work)
