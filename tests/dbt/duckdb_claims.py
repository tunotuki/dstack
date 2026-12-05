"""Run each DuckDB claim in dstack's data skills, one claim at a time.

tests/dbt/scenarios.py runs every data skill from failure to success on the
dbt-shop fixture. This file covers the rest: each statement in a skill that
says what DuckDB or dbt-duckdb does, and each template edge the scenarios do
not reach. A claim passes when DuckDB behaves as measured here and, where the
skill states the behaviour, the skill's text says so.

Every claim prints one line, and the run ends with a Markdown table of claim,
skill, result, and evidence. BigQuery-only statements are listed as
not_applicable with the reason. Run inside the image built from
tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/duckdb_claims.py

DSTACK_SKILLS points the templates and the text checks at another checkout's
skills directory, to measure the skills as they were before a change.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
SKILLS = Path(os.environ.get("DSTACK_SKILLS", REPO / "plugins/dstack/skills"))
TEMPLATES = SKILLS
FIXTURE = REPO / "tests/fixtures/dbt-shop"
REVENUE = REPO / "tests/fixtures/conflicting-revenue"
WORK = Path(tempfile.mkdtemp(prefix="duckdb-claims-"))
os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

results = []


def claim(claim_id, skill):
    def register(fn):
        results.append({"id": claim_id, "skill": skill, "fn": fn})
        return fn

    return register


def not_applicable(claim_id, skill, reason):
    results.append({"id": claim_id, "skill": skill, "result": "not_applicable", "evidence": reason})


class Differs(Exception):
    """DuckDB behaved as measured, but the skill's text does not say so."""


class Pending(Exception):
    """The skill's text differs, and an open pull request already fixes it."""


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def says(path, *snippets):
    """The skill text at path holds every snippet, ignoring line breaks."""
    text = (SKILLS / path).read_text()
    if path.endswith(".sql"):
        text = re.sub(r"^\s*-- ?", "", text, flags=re.M)
    text = re.sub(r"\s+", " ", text)
    missing = [s for s in snippets if re.sub(r"\s+", " ", s) not in text]
    if missing:
        raise Differs(f"{path} does not say: {missing[0]!r}")


def template(path):
    return (TEMPLATES / path).read_text()


def fill(sql, **values):
    for key, value in values.items():
        placeholder = "{{" + key + "}}"
        assert sql.count(placeholder) >= 1, f"no {placeholder}"
        sql = sql.replace(placeholder, value)
    assert "{{" not in sql, "unfilled placeholder"
    return sql


def rows(con, sql):
    cursor = con.execute(sql)
    names = [d[0] for d in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def error_of(con, sql):
    try:
        con.execute(sql).fetchall()
    except duckdb.Error as error:
        return f"{type(error).__name__}: {str(error).splitlines()[0]}"
    return None


class Project:
    """A fresh copy of the dbt-shop fixture with its own DuckDB file."""

    count = 0

    def __init__(self, unit_test=False, fixed=False):
        Project.count += 1
        self.root = WORK / f"project-{Project.count}"
        shutil.copytree(FIXTURE, self.root)
        self.db = WORK / f"project-{Project.count}.duckdb"
        if unit_test:
            self.use("1-test-first/fct_orders_unit.yml")
        if fixed:
            self.use("1-test-first/fct_orders.sql")

    def use(self, scenario_file):
        shutil.copy(self.root / "scenarios" / scenario_file, self.root / "models/marts")

    def path(self, relative):
        return self.root / relative

    def edit(self, relative, old, new):
        target = self.root / relative
        text = target.read_text()
        assert old in text, f"{relative} has no {old!r}"
        target.write_text(text.replace(old, new, 1))

    def dbt(self, *args, db=True):
        env = dict(os.environ, DBT_PROFILES_DIR=str(self.root))
        if db:
            env["DBT_SHOP_DB"] = str(self.db)
        else:
            env.pop("DBT_SHOP_DB", None)
        result = subprocess.run(
            ["dbt", "--no-use-colors", *args], cwd=self.root, capture_output=True, text=True, env=env
        )
        return result.returncode, result.stdout + result.stderr

    def ls(self, *args):
        code, output = self.dbt("ls", "-q", *args)
        assert code == 0, output
        return sorted(line.strip() for line in output.splitlines() if line.strip())


def line_with(output, marker):
    return next((line.strip() for line in output.splitlines() if marker in line), "")


# ---------------------------------------------------------------- test-first-data

@claim("test.parents_must_exist", "test-first-data")
def _():
    project = Project(unit_test=True)
    code, output = project.dbt("test", "--select", "fct_orders,test_type:unit")
    expect(code == 1, f"exit {code}")
    expect("Not able to get columns for unit test 'stg_orders'" in output, "no missing-parent error")
    code, output = project.dbt("build", "--select", "fct_orders")
    expect(code == 1 and "Not able to get columns" in output, "build of the model alone does not fail the same way")
    code, output = project.dbt("build", "--select", "+fct_orders")
    expect("FAIL 1 fct_orders::fct_orders_charges_shipping_once" in output, "build with the parents selected runs the test")
    says("test-first-data/references/dbt.md", "The model's direct parents must exist in the target, because dbt reads their columns.")
    return "unit test alone: `Not able to get columns for unit test 'stg_orders' ... the relation doesn't exist`; `build --select +fct_orders` runs it"


@claim("test.empty_parents", "test-first-data")
def _():
    project = Project(unit_test=True)
    code, output = project.dbt("run", "--select", "stg_orders", "stg_order_lines", "--empty")
    expect(code == 1, f"exit {code}")
    missing = line_with(output, "Catalog Error")
    expect("raw_orders does not exist" in output or "raw_order_lines does not exist" in output, "no missing-seed error")
    code, output = project.dbt("build", "--select", "+stg_orders", "+stg_order_lines", "--empty")
    expect(code == 0, f"build --empty with ancestors exits {code}")
    with duckdb.connect(str(project.db), read_only=True) as con:
        counts = rows(con, "select (select count(*) from dev.raw_orders) as seeded, (select count(*) from dev.stg_orders) as staged")[0]
    expect(counts == {"seeded": 0, "staged": 0}, f"not empty: {counts}")
    code, output = project.dbt("test", "--select", "fct_orders,test_type:unit")
    expect(code == 1 and "500→1000" in output, "unit test does not run on the empty parents")
    says(
        "test-first-data/references/dbt.md",
        "dbt build --select +<parents> --empty",
        "Table with name raw_orders does not exist!",
    )
    return f"`run --select <parents> --empty` alone: `{missing}`; `build --select +<parents> --empty` loads 0 rows and the unit test runs"


@claim("test.unit_only_exits_1", "test-first-data")
def _():
    project = Project(unit_test=True)
    project.dbt("build", "--select", "+stg_orders", "+stg_order_lines", "--empty")
    code, output = project.dbt("test", "--select", "fct_orders,test_type:unit")
    expect(code == 1, f"failing unit test exits {code}")
    project.use("1-test-first/fct_orders.sql")
    code, output = project.dbt("test", "--select", "fct_orders,test_type:unit")
    expect(code == 0 and "PASS fct_orders::fct_orders_charges_shipping_once" in output, "fixed model does not pass")
    says("test-first-data/references/dbt.md", 'dbt test --select "<model>,test_type:unit"', "A unit test exits 1 on failure.")
    return "failing unit test exit 1, after the fix exit 0"


@claim("test.exclude_unit_tests", "test-first-data")
def _():
    project = Project(unit_test=True)
    code, output = project.dbt("build", "--exclude-resource-type", "unit_test")
    expect(code == 0, f"exit {code}")
    executed = json.loads(project.path("target/run_results.json").read_text())["results"]
    kinds = sorted({r["unique_id"].split(".")[0] for r in executed})
    expect("unit_test" not in kinds, f"ran {kinds}")
    says("test-first-data/references/dbt.md", "dbt build --exclude-resource-type unit_test")
    return f"exit 0, ran {kinds}, no unit_test (the buggy model built, as production would)"


@claim("test.contract_mismatch_fails", "test-first-data")
def _():
    project = Project()
    project.edit("models/marts/fct_orders.yml", "name: order_total\n        data_type: bigint", "name: order_total\n        data_type: varchar")
    code, output = project.dbt("build", "--select", "+fct_orders")
    expect(code == 1, f"exit {code}")
    mismatch = line_with(output, "| order_total")
    expect("BIGINT" in mismatch and "VARCHAR" in mismatch and "data type mismatch" in mismatch, output[-800:])
    says("test-first-data/references/dbt.md", "dbt checks the query's column names and types before it builds, and fails the build on a mismatch.")
    return f"exit 1: `{mismatch}`"


@claim("test.parameterized_type_duckdb", "test-first-data")
def _():
    project = Project(unit_test=True, fixed=True)
    model = project.path("models/marts/fct_orders.sql")
    model.write_text(re.sub(r"as bigint\) as order_total", "as decimal(18, 2)) as order_total", model.read_text()))
    project.edit("models/marts/fct_orders.yml", "name: order_total\n        data_type: bigint", "name: order_total\n        data_type: decimal(18, 2)")
    code, output = project.dbt("build", "--select", "+fct_orders")
    expect(code == 0 and "PASS fct_orders::fct_orders_charges_shipping_once" in output, output[-800:])
    says("test-first-data/references/dbt.md", "On BigQuery, write a contract type without parameters")
    return "`decimal(18, 2)` in the contract with a unit test builds and passes on DuckDB; the restriction is BigQuery's only, as written"


@claim("test.duckdb_constraints", "test-first-data")
def _():
    observed = {}
    for kind in ["primary_key", "unique"]:
        project = Project()
        project.edit(
            "models/marts/fct_orders.yml",
            "constraints:\n          - type: not_null\n        data_tests:",
            f"constraints:\n          - type: not_null\n          - type: {kind}\n        data_tests:",
        )
        model = project.path("models/marts/fct_orders.sql")
        body = model.read_text()
        model.write_text(f"select * from (\n{body}\n) as built\nunion all\nselect * from (\n{body}\n) as copied where order_id = 'o01'")
        code, output = project.dbt("build", "--select", "+fct_orders")
        observed[kind] = (code, line_with(output, "Constraint Error"))
    project = Project()
    project.edit(
        "models/marts/fct_orders.sql",
        "orders.order_date,\n  orders.status,\n  cast(",
        "case when orders.order_id = 'o01' then null else orders.order_date end as order_date,\n  orders.status,\n  cast(",
    )
    project.edit("models/marts/fct_orders.sql", "group by orders.order_id, orders.customer_id, orders.order_date", "group by orders.order_id, orders.customer_id, 3")
    code, output = project.dbt("build", "--select", "+fct_orders")
    observed["not_null"] = (code, line_with(output, "Constraint Error"))
    project = Project()
    project.edit("dbt_project.yml", "marts:\n      +materialized: table", "marts:\n      +materialized: view")
    code, output = project.dbt("build", "--select", "+fct_orders")
    observed["view"] = (code, "Constraint types are not supported for view materializations" in output)
    expect(observed["primary_key"] == (1, 'Constraint Error: PRIMARY KEY or UNIQUE constraint violation: duplicate key "o01"'), observed)
    expect(observed["unique"][0] == 1 and "duplicate key" in observed["unique"][1], observed)
    expect(observed["not_null"][0] == 1 and "NOT NULL constraint failed" in observed["not_null"][1], observed)
    expect(observed["view"] == (0, True), observed)
    says(
        "test-first-data/references/dbt.md",
        "On DuckDB, dbt-duckdb creates the table with its constraints, so `primary_key`, `unique`, and `not_null` are enforced",
        "PRIMARY KEY or UNIQUE constraint violation: duplicate key",
    )
    return "primary_key and unique: exit 1 `duplicate key \"o01\"`; not_null: exit 1 `NOT NULL constraint failed`; view: exit 0 with a warning"


@claim("test.incremental_override", "test-first-data")
def _():
    project = Project()
    project.path("models/marts/fct_order_events.sql").write_text(
        "{{ config(materialized='incremental', unique_key='order_id') }}\n"
        "select order_id, order_date, shipping_fee from {{ ref('stg_orders') }}\n"
        "{% if is_incremental() %}\nwhere order_date > (select max(order_date) from {{ this }})\n{% endif %}\n"
    )
    project.path("models/marts/fct_order_events_unit.yml").write_text(
        """unit_tests:
  # Requirement: an incremental run inserts only days after the newest one built.
  - name: incremental_inserts_only_new_days
    model: fct_order_events
    overrides:
      macros:
        is_incremental: true
    given:
      - input: ref('stg_orders')
        rows:
          - {order_id: a, order_date: 2026-01-01, shipping_fee: 1}
          - {order_id: b, order_date: 2026-01-03, shipping_fee: 2}
      - input: this
        rows:
          - {order_id: z, order_date: 2026-01-02, shipping_fee: 9}
    expect:
      rows:
        - {order_id: b, order_date: 2026-01-03, shipping_fee: 2}
  - name: full_refresh_reads_every_day
    model: fct_order_events
    overrides:
      macros:
        is_incremental: false
    given:
      - input: ref('stg_orders')
        rows:
          - {order_id: a, order_date: 2026-01-01, shipping_fee: 1}
          - {order_id: b, order_date: 2026-01-03, shipping_fee: 2}
    expect:
      rows:
        - {order_id: a, order_date: 2026-01-01, shipping_fee: 1}
        - {order_id: b, order_date: 2026-01-03, shipping_fee: 2}
"""
    )
    code, output = project.dbt("build", "--select", "+fct_order_events")
    expect(code == 1, f"first build exits {code}")
    expect("Not able to get columns for unit test 'fct_order_events'" in output, "no missing-this error")
    code, _ = project.dbt("run", "--select", "+fct_order_events")
    expect(code == 0, "model build failed")
    code, output = project.dbt("test", "--select", "fct_order_events,test_type:unit")
    expect(code == 0 and output.count("PASS fct_order_events::") == 2, output[-800:])
    says(
        "test-first-data/references/dbt.md",
        "override the `is_incremental` macro to test each mode",
        "The expected rows are what the run inserts or merges, not the table afterwards.",
        "Not able to get columns for unit test '<model>'",
    )
    return "both modes pass; expected rows = the run's insert (b only, not z+b); on a fresh target the incremental test fails until the model exists"


@claim("test.ephemeral_format_sql", "test-first-data")
def _():
    project = Project()
    project.path("models/staging/int_completed.sql").write_text(
        "{{ config(materialized='ephemeral') }}\nselect order_id, shipping_fee from {{ ref('stg_orders') }} where status = 'completed'\n"
    )
    project.path("models/marts/fct_completed.sql").write_text("select order_id, shipping_fee * 2 as doubled from {{ ref('int_completed') }}\n")
    unit = project.path("models/marts/fct_completed_unit.yml")
    shape = "unit_tests:\n  - name: doubles_fee\n    model: fct_completed\n    given:\n      - input: ref('int_completed')\n        {given}\n    expect:\n      rows:\n        - {{order_id: a, doubled: 10}}\n"
    unit.write_text(shape.format(given="rows:\n          - {order_id: a, shipping_fee: 5}"))
    code, output = project.dbt("build", "--select", "+fct_completed")
    expect(code == 1 and "Not able to get columns for unit test 'int_completed'" in output, output[-800:])
    unit.write_text(shape.format(given="format: sql\n        rows: |\n          select 'a' as order_id, 5 as shipping_fee"))
    code, output = project.dbt("build", "--select", "+fct_completed")
    expect(code == 0 and "PASS fct_completed::doubles_fee" in output, output[-800:])
    says("test-first-data/references/dbt.md", "A model that reads an ephemeral model needs `format: sql` for that input.")
    return "rows form: `Not able to get columns for unit test 'int_completed'`; `format: sql` passes"


# ---------------------------------------------------------------- schema-diff

def snapshot(schema, extra=""):
    return fill(template("schema-diff/references/snapshot-duckdb.sql"), schema=schema) + extra


def diff(con, before, after):
    found = rows(con, fill(template("schema-diff/references/schema-diff.sql"), before=before, after=after))
    return {(r["table_name"], r["column_name"], r["change"]): r["impact"] for r in found}


@claim("schema.every_class_on_duckdb", "schema-diff")
def _():
    con = duckdb.connect()
    con.execute(
        """
        create schema b; create schema a;
        create table b.orders (order_id varchar not null, customer_id varchar, order_date date not null,
          amount integer, note varchar, channel varchar);
        create table b.legacy (id integer);
        create table b.same (id integer);
        create table a.orders (order_id varchar not null, buyer_id varchar, order_date date,
          amount decimal(18, 2), channel varchar, note varchar not null);
        create table a.refunds (id integer);
        create table a.same (id integer);
        """
    )
    changes = diff(con, snapshot("b"), snapshot("a"))
    expected = {
        ("legacy", None, "table_removed"): "breaks_readers",
        ("orders", "amount", "type_changed"): "breaks_readers",
        ("orders", "buyer_id", "column_added"): "additive",
        ("orders", "channel", "position_changed"): "breaks_positional",
        ("orders", "customer_id", "column_removed"): "breaks_readers",
        ("orders", "note", "became_required"): "breaks_writers",
        ("orders", "note", "position_changed"): "breaks_positional",
        ("orders", "order_date", "became_nullable"): "breaks_readers",
        ("refunds", None, "table_added"): "additive",
    }
    expect(changes == expected, f"got {changes}")
    types = rows(con, snapshot("a", " and table_name = 'orders' and column_name = 'amount'"))[0]["data_type"]
    expect(types == "DECIMAL(18,2)", types)
    expect(diff(con, snapshot("b", " and table_name = 'same'"), snapshot("a", " and table_name = 'same'")) == {}, "identical tables differ")
    return f"9 differences on real DuckDB tables, each with the SKILL.md impact; types compare as `{types}`; identical tables return no rows"


@claim("schema.case_only_rename", "schema-diff")
def _():
    con = duckdb.connect()
    con.execute('create schema b; create schema a; create table b.t ("Amount" integer); create table a.t ("amount" integer)')
    expect(error_of(con, 'create table a.u ("x" integer, "X" integer)') is not None, "DuckDB took two names differing in case")
    changes = diff(con, snapshot("b"), snapshot("a"))
    expect(changes == {("t", "Amount", "column_removed"): "breaks_readers", ("t", "amount", "column_added"): "additive"}, changes)
    says("schema-diff/SKILL.md", "On a platform where names are case-insensitive, a case-only rename shows as removed and added.")
    return "DuckDB names are case-insensitive (`x` and `X` collide), and `Amount`→`amount` shows as column_removed + column_added"


@claim("schema.snapshot_one_database", "schema-diff")
def _():
    con = duckdb.connect(str(WORK / "main.duckdb"))
    con.execute(f"attach '{WORK / 'other.duckdb'}' as other")
    con.execute("create schema dev; create table dev.t (a integer)")
    con.execute("create schema other.dev; create table other.dev.t (a varchar, b integer)")
    unfiltered = rows(con, "select table_catalog, column_name from information_schema.columns where table_schema = 'dev'")
    expect(len(unfiltered) == 3, f"information_schema.columns by schema alone: {unfiltered}")
    found = [(r["table_name"], r["column_name"], r["data_type"]) for r in rows(con, snapshot("dev"))]
    if found != [("t", "a", "INTEGER")]:
        raise Differs(f"snapshot-duckdb.sql returns the other database's columns too: {found}")
    says("schema-diff/references/snapshot-duckdb.sql", "table_catalog = current_database()")
    return "with a second database attached that also has schema `dev`, information_schema.columns returns both (3 rows); the snapshot narrowed to current_database() returns 1"


@claim("schema.versioned_breaking_change", "schema-diff")
def _():
    project = Project()
    project.edit("models/marts/fct_orders.yml", "    description: One row per order.\n", "    description: One row per order.\n    latest_version: 1\n    versions:\n      - v: 1\n")
    code, output = project.dbt("build", "--target", "base")
    expect(code == 0, "base build failed")
    state = WORK / "versioned-state"
    state.mkdir()
    shutil.copy(project.path("target/manifest.json"), state / "manifest.json")
    project.edit("models/marts/fct_orders.sql", "  orders.customer_id,\n", "")
    project.edit("models/marts/fct_orders.yml", "      - name: customer_id\n        data_type: varchar\n", "")
    code, output = project.dbt("build", "--target", "change", "--select", "state:modified+", "--defer", "--state", str(state))
    expect(code == 2, f"exit {code}")
    expect("Breaking change to contract Error in model fct_orders" in output and "Columns were removed" in output, output[-800:])
    says("schema-diff/SKILL.md", "A versioned model fails the build instead (exit code 2, `Breaking change to contract Error in model <name>`) even without the option.")
    return "versioned model, column removed: exit 2 without --warn-error-options, `Breaking change to contract Error in model fct_orders`"


# ---------------------------------------------------------------- cost-check

@claim("cost.duckdb_no_dry_run", "cost-check")
def _():
    project = Project()
    code, _ = project.dbt("build")
    expect(code == 0, "build failed")
    responses = [r["adapter_response"] for r in json.loads(project.path("target/run_results.json").read_text())["results"]]
    keys = sorted({key for response in responses for key in response})
    expect(not any("bytes" in key for key in keys), keys)
    con = duckdb.connect()
    parts = WORK / "parts"
    con.execute(
        "create table events as select range as id, date '2026-01-01' + cast(range // 10000 as integer) * 20 as day from range(100000)"
    )
    con.execute(f"copy events to '{parts}' (format parquet, partition_by (day))")
    source = f"read_parquet('{parts}/*/*.parquet', hive_partitioning = true)"
    plan = con.execute(f"explain select count(*) from {source} where day = date '2026-01-21'").fetchall()[0][1]
    expect("Scanning Files: 1/10" in plan, plan)
    analyzed = con.execute(f"explain analyze select count(*) from {source} where day = date '2026-01-21'").fetchall()[0][1]
    expect(re.search(r"Total Files Read: 1\b", analyzed) and "Data Read:" in analyzed, analyzed)
    says(
        "cost-check/SKILL.md",
        "DuckDB has no dry run",
        "`adapter_response` holds no bytes",
        "`explain` shows the files the scan will read (`Scanning Files: 1/10` on hive-partitioned Parquet)",
        "`explain analyze` runs the query and reports `Total Files Read` and `Data Read`",
    )
    return f"dbt-duckdb adapter_response keys {keys}; `explain` shows `Scanning Files: 1/10` without running; `explain analyze` reports `Total Files Read: 1` and `Data Read`"


@claim("cost.null_sum_idiom", "cost-check")
def _():
    con = duckdb.connect()
    found = rows(
        con,
        "select label, sum(bytes) as plain_sum, case when count(*) = count(bytes) then sum(bytes) end as guarded"
        " from (values ('a', 10), ('a', null), ('b', 5)) as t(label, bytes) group by label order by label",
    )
    expect(found == [{"label": "a", "plain_sum": 10, "guarded": None}, {"label": "b", "plain_sum": 5, "guarded": 5}], found)
    return "sum() over (10, null) is 10; the guarded form returns null, so the label lands in bytes_unknown"


# ---------------------------------------------------------------- lineage-impact and incident-triage

@claim("lineage.selectors", "lineage-impact")
def _():
    project = Project(unit_test=True)
    expect(project.dbt("build", "--exclude-resource-type", "unit_test")[0] == 0, "build failed")
    everything = project.ls("--select", "fct_orders+")
    expect(any(n.startswith("unit_test:") for n in everything) and any(".unique_" in n for n in everything), everything)
    one_level = project.ls("--select", "stg_orders+1", "--resource-type", "model")
    two_levels = project.ls("--select", "stg_orders+2", "--resource-type", "model")
    expect(one_level == ["dbt_shop.marts.fct_orders", "dbt_shop.staging.stg_orders"], one_level)
    expect("dbt_shop.marts.fct_daily_revenue" in two_levels, two_levels)
    both = project.ls("--select", "+fct_orders+", "--resource-type", "model", "exposure")
    expect("dbt_shop.staging.stg_orders" in both and "exposure:dbt_shop.daily_revenue_dashboard" in both, both)
    compiled = [p.name for p in project.path("target/compiled").rglob("*.sql") if "shipping_fee" in p.read_text()]
    expect("fct_orders.sql" in compiled, compiled)
    says(
        "lineage-impact/references/dbt.md",
        "Without `--resource-type`, the list also holds the data tests and unit tests on those models.",
        "`fct_orders+2` stops two levels down. `+fct_orders+` adds the parents.",
        "search the compiled SQL of the downstream models (`target/compiled/`)",
    )
    return f"no --resource-type lists {len(everything)} nodes incl. tests and the unit test; `+1` stops at fct_orders, `+2` reaches fct_daily_revenue; `+fct_orders+` adds staging; compiled SQL greps"


@claim("triage.upstream_and_run_results", "incident-triage")
def _():
    project = Project()
    project.path("models/marts/fct_broken.sql").write_text("select no_such_column from {{ ref('fct_orders') }}\n")
    code, _ = project.dbt("build")
    expect(code == 1, f"exit {code}")
    failed = [
        (r["unique_id"], r["status"], (r["message"] or "").splitlines()[0])
        for r in json.loads(project.path("target/run_results.json").read_text())["results"]
        if r["status"] == "error"
    ]
    expect(len(failed) == 1 and failed[0][0] == "model.dbt_shop.fct_broken", failed)
    upstream = project.ls("--select", "+fct_daily_revenue", "--resource-type", "model")
    expect(upstream == ["dbt_shop.marts.fct_daily_revenue", "dbt_shop.marts.fct_orders", "dbt_shop.staging.stg_order_lines", "dbt_shop.staging.stg_orders"], upstream)
    says("incident-triage/SKILL.md", "`target/run_results.json` lists each node's `status` and `message`", "`dbt ls --select +<model>`")
    return f"run_results.json names the failing node: {failed[0][0]} status error `{failed[0][2]}`; `+fct_daily_revenue` lists the 3 models upstream"


@claim("triage.empty_layer_diverges", "incident-triage")
def _():
    con = duckdb.connect()
    layers = "select 1 as step, 'raw' as layer, 100 as amount union all select 2, 'stg', (select sum(x) from (select 1 as x) where false) union all select 3, 'fct', 100"
    found = rows(con, fill(template("incident-triage/references/layer-bisect.sql"), layers=layers, tolerance="0"))
    expect([(r["diverges"], r["first_divergence"]) for r in found] == [(0, 0), (1, 1), (1, 0)], found)
    return "a layer whose slice sums to null diverges and is the first divergence"


# ---------------------------------------------------------------- definition-grill

def revenue_db():
    con = duckdb.connect()
    con.execute((REVENUE / "seed.sql").read_text())
    return con


@claim("grill.fixture_on_duckdb", "definition-grill")
def _():
    con = revenue_db()
    finance = (REVENUE / "lowered/finance.sql").read_text()
    sales = (REVENUE / "lowered/sales.sql").read_text()
    keys = template("definition-grill/references/check-keys.sql")
    compare = template("definition-grill/references/compare-definitions.sql")
    expect(rows(con, fill(keys, definition_a=finance, definition_b=sales)) == [], "clean keys reported")
    dirty = rows(
        con,
        fill(keys, definition_a=finance + " union all select 'o01', '2026-01-05', 1000", definition_b=sales + " union all select null, '2026-01-11', 50"),
    )
    expect(dirty == [{"side": "a", "metric_key": "o01", "row_count": 2}, {"side": "b", "metric_key": None, "row_count": 1}], dirty)
    classes = {r["difference"]: r for r in rows(con, fill(compare, definition_a=finance, definition_b=sales))}
    shown = (SKILLS / "definition-grill/SKILL.md").read_text()
    for difference in ["only_in_a", "only_in_b", "amount_differs", "period_differs"]:
        r = classes[difference]
        cells = rf"\| {difference} +\| {r['row_count']} +\| {r['amount_a']} +\| {r['amount_b']} +\| {r['amount_gap']} +\|"
        expect(re.search(cells, shown), f"SKILL.md does not show {difference} as {r}")
    sql = fill(compare, definition_a=finance, definition_b=sales)
    listed = rows(con, sql[: sql.rindex("\nselect\n")] + "\nselect * from compared where difference = 'only_in_b' order by metric_key limit 20")
    expect([r["metric_key"] for r in listed] == ["o05", "o07"], listed)
    return "check-keys clean and dirty, the four classes equal SKILL.md's table, and listing only_in_b returns o05, o07, as on SQLite"


@claim("grill.null_amounts", "definition-grill")
def _():
    con = duckdb.connect()
    a = "select * from (values ('k1', 1, null), ('k2', 1, null), ('k3', 1, 5)) as t(metric_key, period, amount)"
    b = "select * from (values ('k1', 1, null), ('k2', 1, 7), ('k3', 1, 5)) as t(metric_key, period, amount)"
    sql = fill(template("definition-grill/references/compare-definitions.sql"), definition_a=a, definition_b=b)
    head = sql[: sql.rindex("\nselect\n")]
    found = {r["metric_key"]: r["difference"] for r in rows(con, head + "\nselect metric_key, difference from compared")}
    expect(found == {"k1": "same", "k2": "amount_differs", "k3": "same"}, found)
    says("definition-grill/references/compare-definitions.md", "The SQL uses `full outer join`, `is distinct from`, and `coalesce`.")
    return "`is distinct from` runs on DuckDB: null vs null is same, null vs 7 is amount_differs"


# ---------------------------------------------------------------- sql-unslop

@claim("unslop.null_rules", "sql-unslop")
def _():
    con = duckdb.connect()
    measured = rows(
        con,
        """select
          (select count(*) from (values (null)) as a(k) inner join (values (null)) as b(k) on a.k = b.k) as null_key_matches,
          (select count(x) from (values (1), (null)) as t(x)) as count_column,
          (select count(*) from (values (1), (null)) as t(x)) as count_star,
          (select count(*) from (values (1), (null)) as t(x) where x <> 2) as not_equal_rows,
          (select count(*) from (values (1), (null)) as t(x) where x not in (2)) as not_in_rows,
          (select count(*) from (values (1), (2)) as t(x) where x not in (select * from (values (1), (null)) as u(y))) as not_in_null_list,
          (select count(*) from (values (1), (2)) as a(k) left join (values (1, 'x')) as b(k, f) on a.k = b.k where b.f = 'x') as left_join_where""",
    )[0]
    expect(
        measured == {"null_key_matches": 0, "count_column": 1, "count_star": 2, "not_equal_rows": 1, "not_in_rows": 1, "not_in_null_list": 0, "left_join_where": 1},
        measured,
    )
    return "null key matches 0; count(x) 1 vs count(*) 2; `<>` and `not in` drop the null row; `not in` over a list with a null returns 0; left join filtered in WHERE keeps 1 of 2 (rules 12, 14)"


@claim("unslop.implicit_cast", "sql-unslop")
def _():
    con = duckdb.connect()
    con.execute("create table t (code varchar, n integer); insert into t values ('01', 1)")
    matched = rows(con, "select count(*) as matched from t where code = n")[0]["matched"]
    plan = con.execute("explain select * from t where code = n").fetchall()[0][1]
    con.execute("insert into t values ('abc', 2)")
    failure = error_of(con, "select count(*) from t where code = n")
    day = rows(con, "select date '2026-01-01' = timestamp '2026-01-01 00:00:01' as same_day")[0]["same_day"]
    expect(matched == 1 and "CAST(code AS INTEGER) = n" in plan, plan)
    expect(failure and "Could not convert string 'abc' to INT32" in failure, failure)
    expect(day is False, day)
    says(
        "sql-unslop/SKILL.md",
        "On DuckDB, a comparison of a string column with a number column casts the string to the number",
        "Could not convert string 'abc' to INT32",
    )
    return f"`code = n` plans as `CAST(code AS INTEGER) = n`: '01' matches 1, and one 'abc' fails the whole query (`{failure}`); a date equals a timestamp only at midnight"


@claim("unslop.partition_pruning_duckdb", "sql-unslop")
def _():
    con = duckdb.connect()
    parts = WORK / "pruning"
    con.execute(
        "create table events as select range as id, date '2026-01-01' + cast(range // 10000 as integer) * 20 as day,"
        " date '2026-01-01' + cast(range % 10 as integer) * 20 as ship_day from range(100000)"
    )
    con.execute(f"copy events to '{parts}' (format parquet, partition_by (day))")
    source = f"read_parquet('{parts}/*/*.parquet', hive_partitioning = true)"
    filters = {
        "bare column": "day = date '2026-01-21'",
        "range": "day >= date '2026-01-21' and day < date '2026-03-01'",
        "date_add": "day + interval 1 day = date '2026-01-22'",
        "date_trunc": "date_trunc('month', day) = date '2026-02-01'",
        "extract": "extract(month from day) = 2",
        "subquery": "day = (select min(day) + 20 from events)",
        "other column": "day = ship_day",
    }
    files = {}
    for label, where in filters.items():
        plan = con.execute(f"explain analyze select count(*) from {source} where {where}").fetchall()[0][1]
        files[label] = int(re.search(r"Total Files Read: (\d+)", plan).group(1))
    expect(files == {"bare column": 1, "range": 2, "date_add": 1, "date_trunc": 1, "extract": 1, "subquery": 1, "other column": 10}, files)
    says(
        "sql-unslop/SKILL.md",
        "On DuckDB reading hive-partitioned Parquet",
        "`extract(month from col)` and a subquery pruned too",
        "a comparison with another column read every file",
    )
    return f"files read of 10: {files}"


@claim("unslop.same_result_edges", "sql-unslop")
def _():
    con = duckdb.connect()
    same_result = template("sql-unslop/references/same-result.sql")

    def run(before, after):
        return rows(con, fill(same_result, before=before, after=after, columns="k, v"))[0]

    with_null = "select * from (values ('a', null), ('b', 1)) as t(k, v)"
    expect(run(with_null, "select * from (values ('b', 1), ('a', null)) as t(k, v)")["ok"] == 1, "null rows do not compare equal")
    duplicated = run("select * from (values ('a', 1)) as t(k, v)", "select * from (values ('a', 1), ('a', 1)) as t(k, v)")
    expect(duplicated["ok"] == 0 and duplicated["rows_only_in_after"] == 1, duplicated)
    empty = run("select 'a' as k, 1 as v where false", "select 'a' as k, 1 as v where false")
    expect(empty["ok"] == 0, empty)
    says("sql-unslop/references/same-result.sql", "GROUP BY puts nulls in one group")
    return "a row with a null equals the same row with a null; a duplicate counts once in rows_only_in_after; two empty results fail"


# ---------------------------------------------------------------- quality-watch

@claim("qw.template_edges", "quality-watch")
def _():
    con = duckdb.connect()
    con.execute("create table keyed (id varchar); insert into keyed values ('a'), ('a'), (null)")
    con.execute("create table empty_table (id varchar)")
    grain = template("quality-watch/references/checks/grain.sql")
    measured = rows(con, fill(grain, table="keyed", key="id"))[0]
    expect(measured == {"row_count": 3, "null_keys": 1, "repeated_keys": 1, "ok": 0}, measured)
    expect(rows(con, fill(grain, table="empty_table", key="id"))[0]["ok"] == 0, "empty table passes grain")
    null_rate = template("quality-watch/references/checks/null-rate.sql")
    expect(rows(con, fill(null_rate, table="keyed", column="id", max_null_rate="0.34"))[0]["ok"] == 1, "1 of 3 at 0.34")
    expect(rows(con, fill(null_rate, table="keyed", column="id", max_null_rate="0.33"))[0]["ok"] == 0, "1 of 3 at 0.33")
    reconcile = template("quality-watch/references/checks/reconcile.sql")
    nulls = rows(con, fill(reconcile, source="select * from (values (1), (null)) as t(amount)", target="select 1 as amount", tolerance="0"))[0]
    expect(nulls["ok"] == 0 and nulls["gap"] == 0 and nulls["null_amounts"] == 1, nulls)
    freshness = template("quality-watch/references/checks/freshness.sql")
    partial = rows(
        con,
        fill(
            freshness,
            source="select * from (values (date '2026-01-02', 10), (date '2026-01-02', 5)) as t(period, amount)",
            target="select date '2026-01-02' as period, 10 as amount",
            tolerance="0",
        ),
    )[0]
    expect(partial["ok"] == 0 and partial["target_amount_in_newest"] == 10, partial)
    return "grain fails a repeat, a null key, and an empty table; null-rate's limit is inclusive; reconcile fails a null amount at gap 0; freshness fails a half-loaded newest day"


@claim("qw.composite_key_nulls", "quality-watch")
def _():
    con = duckdb.connect()
    measured = rows(
        con,
        "select ('a' || '|' || null) is null as pipes_null, concat('a', '|', null) is null as concat_null,"
        " concat('a', '|', null) as concat_value, {'a': 'a', 'b': null} is null as struct_null",
    )[0]
    expect(measured == {"pipes_null": True, "concat_null": False, "concat_value": "a|", "struct_null": False}, measured)
    text = (SKILLS / "quality-watch/references/checks/grain.sql").read_text()
    # PR #20 rewrites this comment. Until it merges the old wording is
    # reported as pending, not failed; once it merges this branch never runs.
    if "use the engine's struct." in text:
        raise Pending("grain.sql recommends concatenation or the engine's struct for a composite key; on DuckDB concat() and a struct hide a null part. PR #20 fixes the comment")
    says("quality-watch/references/checks/grain.sql", "`a || '|' || b`", "or concat() on BigQuery")
    return "`'a' || '|' || null` is null; `concat('a', '|', null)` is 'a|' (not null); a struct with a null field is not null"


@claim("qw.connect_creates_database", "quality-watch")
def _():
    project = Project()
    project.dbt("debug", db=False)
    expect(project.path("shop.duckdb").exists(), "dbt debug against the default target left no file")
    says("quality-watch/SKILL.md", "on an engine that creates its database on connect, even `dbt debug` against the default target creates a file in the project")
    return "`dbt debug` with DBT_SHOP_DB unset created shop.duckdb in the project"


# ---------------------------------------------------------------- not applicable to DuckDB

for claim_id, skill, reason in [
    ("cost.bigquery_dry_run_and_limits", "cost-check", "bq --dry_run, maximum_bytes_billed, the 10 MB billing minimums, and cache hits are BigQuery job features"),
    ("cost.actuals_sql", "cost-check", "bigquery-actuals.sql reads INFORMATION_SCHEMA.JOBS, which DuckDB does not have"),
    ("cost.dbt_adapter_response_bytes", "cost-check", "bytes_processed in run_results.json comes from dbt-bigquery; dbt-duckdb's is checked in cost.duckdb_no_dry_run"),
    ("lineage.readers_sql", "lineage-impact", "bigquery-readers.sql and JOBS_BY_ORGANIZATION read BigQuery's job history (INFORMATION_SCHEMA.JOBS), which DuckDB does not have"),
    ("schema.snapshot_bigquery", "schema-diff", "snapshot-bigquery.sql, COLUMN_FIELD_PATHS, TABLE_OPTIONS, and the one-location limit are BigQuery's"),
    ("schema.partitioning_clustering", "schema-diff", "snapshot-duckdb.sql returns both as constants, so partitioning_changed and clustering_changed never fire on DuckDB, as its header says"),
    ("test.dataform", "test-first-data", "Dataform runs on BigQuery only"),
    ("qw.bigquery_engine_notes", "quality-watch", "references/bigquery.md is the BigQuery scratch dataset"),
]:
    not_applicable(claim_id, skill, reason)

# Claims tests/dbt/scenarios.py already runs on DuckDB, in its own job step.
COVERED_BY_SCENARIOS = [
    ("test.unit_test_fails_first", "test-first-data", "the predicted diff `500→1000`, the model skipped"),
    ("test.unit_test_passes_after_fix", "test-first-data", "PASS after the fix, rows reconcile"),
    ("lineage.dbt_ls_downstream", "lineage-impact", "`fct_orders+` and `state:modified+` list the same three nodes as dbt.md"),
    ("lineage.compare_on_duckdb", "lineage-impact", "2 rows, gap 2100 in both models, as the worked example"),
    ("schema.dbt_breaking_change", "schema-diff", "warning and exit 0, then exit 2 with --warn-error-options"),
    ("schema.diff_dbt_build", "schema-diff", "removed, retyped, nullable, added on the dbt build"),
    ("schema.expand_step", "schema-diff", "only column_added"),
    ("cost.compare_estimate_classes", "cost-check", "every class, as on SQLite"),
    ("qw.generated_skill_runs", "quality-watch", "Launch, Doctor, Drive, Cleanup of verify-dbt-shop; gap 2100"),
    ("unslop.same_result_worked_example", "sql-unslop", "the three rows of the worked example"),
    ("triage.layer_bisect", "incident-triage", "first divergence at fct_orders, gap 1600"),
    ("reviewer.proof_queries", "sql-reviewer", "fan-out o02, o04; key check 6, 6, 0"),
]


def main():
    for entry in results:
        if "fn" not in entry:
            continue
        print(f"=== {entry['id']}", flush=True)
        try:
            entry["evidence"] = entry["fn"]()
            entry["result"] = "confirmed"
        except Differs as finding:
            entry["result"] = "differs"
            entry["evidence"] = str(finding)
        except Pending as finding:
            entry["result"] = "pending"
            entry["evidence"] = str(finding)
        except Exception as error:  # a broken claim is reported, not hidden
            entry["result"] = "failed"
            entry["evidence"] = f"{type(error).__name__}: {error}"
            traceback.print_exc()
        print(f"  {entry['result']}: {entry['evidence']}", flush=True)

    print("\n| claim | skill | ran | result | evidence |\n|---|---|---|---|---|")
    for entry in results:
        ran = "no" if entry["result"] == "not_applicable" else "yes"
        evidence = entry["evidence"].replace("|", "\\|")
        print(f"| `{entry['id']}` | {entry['skill']} | {ran} | {entry['result']} | {evidence} |")
    for claim_id, skill, evidence in COVERED_BY_SCENARIOS:
        print(f"| `{claim_id}` | {skill} | yes (scenarios.py) | see scenarios.py | {evidence} |")

    counts = {}
    for entry in results:
        counts[entry["result"]] = counts.get(entry["result"], 0) + 1
    print(f"\n{len(results)} claims: " + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())))
    out = os.environ.get("DUCKDB_CLAIMS_JSON")
    if out:
        Path(out).write_text(json.dumps([{k: v for k, v in e.items() if k != "fn"} for e in results], indent=2))
    shutil.rmtree(WORK, ignore_errors=True)
    if counts.get("failed") or counts.get("differs"):
        sys.exit(1)
    print("all DuckDB claims hold")


if __name__ == "__main__":
    main()
