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

Run inside the image built from tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/scenarios.py
"""

import json
import os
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

print()
if failures:
    print(f"{len(failures)} check(s) failed:")
    for failure in failures:
        print(f"  - {failure}")
    sys.exit(1)
print("all scenarios passed")
shutil.rmtree(work)
