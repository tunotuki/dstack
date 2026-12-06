"""Run modeling-conventions on a synthetic dbt project.

The model-shop fixture is a dbt-duckdb project whose prod target is one DuckDB
file. The script loads raw customers and orders day by day, snapshots the
customers, builds the models, and asserts what the skill says:

  layers        the shipped project passes check_conventions.py; a mart that
                reads a source, a staging model that joins another staging
                model, an intermediate model that reads a snapshot, a model
                outside every layer folder, and a staging model without the
                stg_ prefix each build with dbt build and are each reported;
                a base model under staging passes, and a mart that reads it is
                reported; staging builds views and marts tables
  type 2        the snapshot keeps one current row per customer and the
                ranges meet without overlapping; scd2-checks.sql returns no
                row; an order joins the version valid when it was placed, and
                the current dimension restates it; two changes between
                snapshot runs leave one version; a change that does not move
                updated_at is missed by the timestamp strategy and caught by
                the check strategy; hard_deletes decides whether a deleted
                customer stays current; a duplicated key gives two current
                rows that dbt's own run does not stop and scd2-checks.sql
                reports
  partitions    partition-profile.sql counts days, months, null rows, and rows
                outside BigQuery's partition range
  conformed     a mart that rebuilds the customer from staging is
                BYPASSES_DIMENSION and counts the test account the dimension
                excludes, also through an ephemeral staging model; a mart that
                reads the orders the dimension also uses is not; a conformed
                dimension without its entity, or with a wrong one, is reported
  descriptions  `dbt docs generate` lists a description for every model,
                snapshot, source, and built column; a model without one, a
                description without its grain, and a column added in SQL only
                are reported, and dbt's snapshot column names are exempt on
                snapshots only; missing, broken, and empty artifacts exit 2;
                a model from an installed package is skipped

Run inside the image built from tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/model_scenarios.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests/fixtures/model-shop"
SKILL = REPO / "plugins/dstack/skills/modeling-conventions"
CHECK = SKILL / "references/check_conventions.py"
WORK = Path(tempfile.mkdtemp(prefix="model-"))
os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

failures = []
skill_text = (SKILL / "SKILL.md").read_text() if (SKILL / "SKILL.md").exists() else ""


def step(title):
    print(f"\n=== {title}", flush=True)


def check(condition, message):
    print(f"  {'ok' if condition else 'FAIL'}: {message}", flush=True)
    if not condition:
        failures.append(message)


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


def says(*snippets, doc=None):
    return all(flat(s) in flat(doc if doc is not None else skill_text) for s in snippets)


def fill(template, values):
    sql = (SKILL / "references" / template).read_text()
    for key, value in values.items():
        assert "{{" + key + "}}" in sql, (template, key)
        sql = sql.replace("{{" + key + "}}", value)
    assert not re.search(r"\{\{\w+\}\}", sql), template
    return sql


CUSTOMERS = [
    # customer_id, segment, country, is_test, updated_at
    ("c1", "smb", "jp", False, "2026-11-01 08:00:00"),
    ("c2", "smb", "jp", False, "2026-11-01 08:00:00"),
    ("c3", "mid", "us", False, "2026-11-01 08:00:00"),
    ("c4", "mid", "de", False, "2026-11-01 08:00:00"),
    ("c5", "enterprise", "jp", True, "2026-11-01 08:00:00"),
]


class Project:
    def __init__(self, name="model-shop"):
        self.root = WORK / name
        shutil.copytree(FIXTURE, self.root)
        self.db = self.root / "warehouse.duckdb"
        self.env = {**os.environ, "DBT_PROFILES_DIR": str(self.root), "MODEL_DB": str(self.db)}
        with duckdb.connect(str(self.db)) as con:
            con.execute("create schema raw")
            con.execute("create table raw.customers (customer_id varchar, segment varchar, country varchar,"
                        " is_test boolean, updated_at timestamp)")
            con.execute("create table raw.orders (order_id varchar, customer_id varchar, ordered_at timestamp,"
                        " amount integer)")
            con.executemany("insert into raw.customers values (?, ?, ?, ?, ?)", CUSTOMERS)

    def order(self, order_id, customer_id, ordered_at, amount):
        self.execute("insert into raw.orders values (?, ?, ?, ?)", [order_id, customer_id, ordered_at, amount])

    def change(self, customer_id, updated_at=None, **columns):
        sets = ", ".join(f"{k} = ?" for k in columns) + (", updated_at = ?" if updated_at else "")
        params = list(columns.values()) + ([updated_at] if updated_at else []) + [customer_id]
        self.execute(f"update raw.customers set {sets} where customer_id = ?", params)

    def dbt(self, *args):
        result = subprocess.run(["dbt", "--no-use-colors", *args], cwd=self.root, env=self.env,
                                capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr

    def conventions(self):
        result = subprocess.run([sys.executable, str(CHECK), str(self.root)], capture_output=True, text=True)
        output = result.stdout + result.stderr
        print("  | " + "\n  | ".join(output.strip().splitlines()), flush=True)
        return result.returncode, output

    def execute(self, sql, params=None):
        with duckdb.connect(str(self.db)) as con:
            return con.execute(sql, params or []).fetchall()

    def query(self, sql):
        with duckdb.connect(str(self.db), read_only=True) as con:
            cursor = con.execute(sql)
            names = [d[0] for d in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def edit(self, relative, old, new):
        path = self.root / relative
        text = path.read_text()
        assert old in text, (relative, old)
        path.write_text(text.replace(old, new))
        return text

    def restore(self, relative, text):
        (self.root / relative).write_text(text)

    def remove(self, relative):
        (self.root / relative).unlink()

    def drop(self, name, schema="prod"):
        """Drop a relation a removed model left behind, as whatever kind it is."""
        rows = self.query(f"select table_type from information_schema.tables"
                          f" where table_schema = '{schema}' and table_name = '{name}'")
        if rows:
            kind = "view" if rows[0]["table_type"] == "VIEW" else "table"
            self.execute(f"drop {kind} {schema}.{name}")


def scd2(project, relation, key="customer_id", valid_from="dbt_valid_from", valid_to="dbt_valid_to",
         is_current="valid_to is null"):
    return project.query(fill("scd2-checks.sql", {"history": relation, "key": key, "valid_from": valid_from,
                                                  "valid_to": valid_to, "is_current": is_current}))


def history(project, customer_id, relation="prod_snapshots.snap_shop__customers"):
    return project.query(f"select segment, country, dbt_valid_from, dbt_valid_to from {relation}"
                         f" where customer_id = '{customer_id}' order by dbt_valid_from")


def finish():
    print(f"\n{len(failures)} failure(s)")
    for message in failures:
        print(f"  - {message}")
    return 1 if failures else 0


SNAP = "prod_snapshots.snap_shop__customers"
CHECK_SNAP = "prod_snapshots.snap_shop__customers_check"
IGNORE_SNAP = "prod_snapshots.snap_shop__customers_ignore"


def add_variant_snapshots(project):
    """Two more snapshots of the same source, for comparison only: the check
    strategy without updated_at, and the timestamp strategy with hard_deletes
    left at its default (ignore)."""
    text = (project.root / "snapshots/snap_shop__customers.yml").read_text()
    check_text = (text.replace("name: snap_shop__customers", "name: snap_shop__customers_check")
                  .replace("      strategy: timestamp\n      updated_at: updated_at\n",
                           "      strategy: check\n      check_cols: [segment, country]\n"))
    ignore_text = (text.replace("name: snap_shop__customers", "name: snap_shop__customers_ignore")
                   .replace("      hard_deletes: invalidate\n", ""))
    assert check_text != text and ignore_text != text and "check_cols" in check_text
    assert "hard_deletes" not in ignore_text
    project.write("snapshots/snap_shop__customers_check.yml", check_text)
    project.write("snapshots/snap_shop__customers_ignore.yml", ignore_text)


def layers(project):
    step("layers: what each layer builds")
    kinds = {r["table_name"]: r["table_type"] for r in project.query(
        "select table_name, table_type from information_schema.tables where table_schema = 'prod'")}
    check(kinds.get("stg_shop__orders") == "VIEW" and kinds.get("int_orders__segment_at_order") == "VIEW",
          f"staging and intermediate build views (stg_shop__orders: {kinds.get('stg_shop__orders')})")
    check(kinds.get("fct_orders") == "BASE TABLE" and kinds.get("dim_customers") == "BASE TABLE",
          f"marts build tables (fct_orders: {kinds.get('fct_orders')})")

    def variant(title, relative, new_text, expected, edit=None):
        step(f"layers: {title}")
        name = Path(relative).stem
        original = (project.root / relative).read_text() if (project.root / relative).exists() else None
        if edit:
            project.edit(relative, *edit)
        else:
            project.write(relative, new_text)
        code, output = project.dbt("build", "--select", name)
        check(code == 0, f"dbt build --select {name} exits 0: dbt itself does not enforce layers (got {code})")
        if code != 0:
            print(output[-2000:])
        code, output = project.dbt("docs", "generate")
        check(code == 0, f"dbt docs generate exits 0 (got {code})")
        code, output = project.conventions()
        check(code == 1 and expected in output, f"the check exits 1 and prints {expected!r}")
        if original is None:
            project.remove(relative)
            project.drop(name)
        else:
            project.restore(relative, original)
            project.dbt("build", "--select", name)
        return output

    variant("a mart that reads a source", "models/marts/finance/revenue_by_segment.sql", None,
            "LAYER model.model_shop.revenue_by_segment (marts) reads source.model_shop.shop.orders (source)",
            edit=("from {{ ref('fct_orders') }} as orders",
                  "from {{ source('shop', 'orders') }} as raw_orders\n"
                  "inner join {{ ref('fct_orders') }} as orders on orders.order_id = raw_orders.order_id"))
    variant("a staging model that joins another staging model", "models/staging/shop/stg_shop__orders.sql", None,
            "LAYER model.model_shop.stg_shop__orders (staging) reads model.model_shop.stg_shop__customers (staging)",
            edit=("from source\n", "from source\n"
                  "where customer_id in (select customer_id from {{ ref('stg_shop__customers') }})\n"))
    variant("an intermediate model that reads a snapshot", "models/intermediate/int_orders__segment_at_order.sql",
            None, "LAYER model.model_shop.int_orders__segment_at_order (intermediate) reads "
                  "snapshot.model_shop.snap_shop__customers (snapshot)",
            edit=("select * from {{ ref('stg_shop__customers_history') }}",
                  "select customer_id, lower(segment) as segment, dbt_valid_from as valid_from,"
                  " dbt_valid_to as valid_to from {{ ref('snap_shop__customers') }}"))
    variant("a model outside every layer folder", "models/scratch/order_counts.sql",
            "select count(*) as orders from {{ ref('fct_orders') }}\n",
            "NO_LAYER model.model_shop.order_counts")
    variant("a staging model without the stg_ prefix", "models/staging/shop/shop_order_ids.sql",
            "select order_id from {{ source('shop', 'orders') }}\n",
            "NAMING model.model_shop.shop_order_ids is in staging and does not start with stg_ or base_")
    base_models(project)
    project.dbt("docs", "generate")


BASE_YML = """models:
  - name: base_shop__customers
    description: One row per customer in the shop system, as the source sends it. A base model that stg_shop__customers reads, where a deletes table would be joined.
    columns:
      - name: customer_id
        description: "{{ doc('customer_id') }}"
      - name: segment
        description: The segment as the source spells it.
      - name: country
        description: The country as the source spells it.
      - name: is_test
        description: True for the shop's own test accounts.
      - name: updated_at
        description: When the source last changed the row.
"""


def base_models(project):
    step("layers: a base model under staging, read by its staging model")
    stg = "models/staging/shop/stg_shop__customers.sql"
    project.write("models/staging/shop/base/base_shop__customers.sql",
                  "select * from {{ source('shop', 'customers') }}\n")
    project.write("models/staging/shop/base/_base__models.yml", BASE_YML)
    original = project.edit(stg, "{{ source('shop', 'customers') }}", "{{ ref('base_shop__customers') }}")
    code, output = project.dbt("build", "--select", "base_shop__customers", "stg_shop__customers")
    check(code == 0, f"dbt build of base_shop__customers and stg_shop__customers exits 0 (got {code})")
    if code != 0:
        print(output[-2000:])
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 0 and "0 finding(s)" in output,
          "the check exits 0: a base_ model under staging reads the source, and the stg_ model reads it")

    step("layers: a mart that reads a base model")
    mart = "models/marts/marketing/customer_countries.sql"
    project.write(mart, "select country, count(*) as customers from {{ ref('base_shop__customers') }} group by 1\n")
    code, _ = project.dbt("build", "--select", "customer_countries")
    check(code == 0, f"the mart builds (got {code})")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    expected = "LAYER model.model_shop.customer_countries (marts) reads model.model_shop.base_shop__customers (base)"
    check(code == 1 and expected in output, f"the check exits 1 and prints {expected!r}")
    project.remove(mart)
    project.drop("customer_countries")

    project.restore(stg, original)
    shutil.rmtree(project.root / "models/staging/shop/base")
    code, _ = project.dbt("build", "--select", "stg_shop__customers")
    project.drop("base_shop__customers")
    check(code == 0, f"restored: stg_shop__customers reads the source again and builds (got {code})")


def descriptions(project):
    step("descriptions: dbt docs generate lists every one")
    manifest = json.loads((project.root / "target/manifest.json").read_text())
    catalog = json.loads((project.root / "target/catalog.json").read_text())
    nodes = {u: n for u, n in manifest["nodes"].items() if n["resource_type"] in ("model", "snapshot")}
    undescribed = [u for u, n in nodes.items() if not n["description"].strip()]
    undescribed += [u for u, n in manifest["sources"].items() if not n["description"].strip()]
    empty_columns = [f"{u}.{c}" for u, n in nodes.items() for c, col in n["columns"].items()
                     if not col["description"].strip()]
    built = sum(len(catalog["nodes"][u]["columns"]) for u in nodes if u in catalog["nodes"])
    check(not undescribed and not empty_columns,
          f"{len(nodes)} models and snapshots and {len(manifest['sources'])} sources, every one described,"
          f" and every declared column ({built} built columns in the catalog)")
    resolved = manifest["nodes"]["model.model_shop.fct_orders"]["columns"]["customer_id"]["description"]
    check(resolved.startswith("The customer's identifier in the shop system."),
          "a {{ doc('customer_id') }} description is resolved into the manifest: " + resolved.splitlines()[0])

    step("descriptions: a model without a description, and one without its grain")
    yml = "models/marts/_marts__models.yml"
    original = project.edit(yml, "    description: One row per segment, with the revenue",
                            "    description: Revenue by segment, with the revenue")
    project.edit(yml, "    description: One row per current segment, with the number of reportable customers in it.\n",
                 "")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 1 and "NO_GRAIN model.model_shop.revenue_by_segment" in output
          and "UNDESCRIBED_MODEL model.model_shop.customers_by_segment" in output,
          "the check exits 1 with NO_GRAIN for revenue_by_segment and UNDESCRIBED_MODEL for customers_by_segment")
    project.restore(yml, original)

    step("descriptions: a column added in SQL without YAML")
    sql = "models/marts/core/fct_orders.sql"
    original = project.edit(sql, "    amount,\n", "    amount,\n    amount * 0.1 as tax,\n    ordered_at as dbt_valid_from,\n")
    code, _ = project.dbt("build", "--select", "fct_orders")
    check(code == 0, "dbt build of fct_orders with a new tax column exits 0: dbt does not require YAML for it")
    project.dbt("docs", "generate")
    manifest = json.loads((project.root / "target/manifest.json").read_text())
    catalog = json.loads((project.root / "target/catalog.json").read_text())
    node = "model.model_shop.fct_orders"
    in_manifest = "tax" in manifest["nodes"][node]["columns"]
    in_catalog = "tax" in {c.lower() for c in catalog["nodes"][node]["columns"]}
    check(not in_manifest and in_catalog, f"manifest lists tax: {in_manifest}; catalog lists it: {in_catalog}")
    code, output = project.conventions()
    check(code == 1 and "UNDESCRIBED_COLUMN model.model_shop.fct_orders.tax" in output,
          "the check exits 1 and names UNDESCRIBED_COLUMN model.model_shop.fct_orders.tax")
    check("UNDESCRIBED_COLUMN model.model_shop.fct_orders.dbt_valid_from" in output,
          "a model's column named like dbt's snapshot columns is not exempt: UNDESCRIBED_COLUMN ...fct_orders.dbt_valid_from")
    project.restore(sql, original)
    project.dbt("build", "--select", "fct_orders")

    step("descriptions: a declared model that was not built, missing artifacts, an empty catalog")
    project.execute("drop table prod.customers_by_segment")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 1 and "NOT_IN_CATALOG model.model_shop.customers_by_segment" in output,
          "a model dropped from the warehouse is NOT_IN_CATALOG")
    project.dbt("build", "--select", "customers_by_segment")
    project.dbt("docs", "generate")
    catalog_path = project.root / "target/catalog.json"
    saved = catalog_path.read_text()
    data = json.loads(saved)
    data["nodes"], data["sources"] = {}, {}
    catalog_path.write_text(json.dumps(data))
    code, output = project.conventions()
    check(code == 2 and "EMPTY_CATALOG" in output, f"an empty catalog exits 2 (got {code})")
    catalog_path.write_text(saved[: len(saved) // 2])
    code, output = project.conventions()
    check(code == 2 and "INVALID_JSON" in output and "Traceback" not in output,
          f"a truncated catalog exits 2 with INVALID_JSON, not a traceback (got {code})")
    catalog_path.unlink()
    code, output = project.conventions()
    check(code == 2 and "MISSING" in output, f"a missing catalog exits 2 (got {code})")
    catalog_path.write_text(saved)


def packages(project):
    step("packages: a model from an installed package is not the project's to check")
    project.write("vendor_pkg/dbt_project.yml", 'name: vendor_pkg\nversion: "1.0.0"\nconfig-version: 2\n')
    project.write("vendor_pkg/models/vendor_orders.sql", "select 1 as id\n")
    project.write("packages.yml", "packages:\n  - local: vendor_pkg\n")
    code, output = project.dbt("deps")
    check(code == 0, f"dbt deps installs the local package (got {code})")
    project.dbt("docs", "generate")
    manifest = json.loads((project.root / "target/manifest.json").read_text())
    check("model.vendor_pkg.vendor_orders" in manifest["nodes"],
          "the manifest lists model.vendor_pkg.vendor_orders: no layer folder, no description, not built")
    code, output = project.conventions()
    check(code == 0 and "vendor_pkg" not in output, f"the check skips the package's model and exits {code}")
    project.remove("packages.yml")
    (project.root / "package-lock.yml").unlink(missing_ok=True)
    shutil.rmtree(project.root / "vendor_pkg")
    shutil.rmtree(project.root / "dbt_packages", ignore_errors=True)
    code, output = project.dbt("docs", "generate")
    check(code == 0, f"without the package, dbt docs generate exits 0 again (got {code})")
    if code != 0:
        print(output[-2000:])


def conformed(project):
    step("conformed: a mart that rebuilds the customer from staging")
    before = {r["segment"]: r["customers"] for r in project.query("select * from prod.customers_by_segment")}
    relative = "models/marts/marketing/customers_by_segment.sql"
    original = (project.root / relative).read_text()
    project.write(relative, "-- Customers by segment, built here from staging.\n"
                            "select segment, count(*) as customers\n"
                            "from {{ ref('stg_shop__customers') }}\n"
                            "group by 1\n")
    code, _ = project.dbt("build", "--select", "customers_by_segment")
    check(code == 0, "the rebuilt mart builds and passes its tests")
    after = {r["segment"]: r["customers"] for r in project.query("select * from prod.customers_by_segment")}
    check(sum(after.values()) == sum(before.values()) + 1 and after.get("enterprise", 0) == before.get("enterprise", 0) + 1,
          f"it counts {sum(after.values())} customers against the dimension's {sum(before.values())}: "
          f"the test account c5 is back in enterprise ({before} -> {after})")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 1 and "BYPASSES_DIMENSION model.model_shop.customers_by_segment reads "
                        "model.model_shop.stg_shop__customers" in output,
          "the check exits 1 with BYPASSES_DIMENSION for customers_by_segment")

    step("conformed: the same bypass through an ephemeral staging model")
    stg = "models/staging/shop/stg_shop__customers.sql"
    stg_original = project.edit(stg, "with source as", "{{ config(materialized='ephemeral') }}\nwith source as")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 1 and "BYPASSES_DIMENSION model.model_shop.customers_by_segment reads "
                        "model.model_shop.stg_shop__customers" in output,
          "the check still exits 1 with BYPASSES_DIMENSION when stg_shop__customers is ephemeral")
    project.restore(stg, stg_original)

    step("conformed: the dimension gains an attribute from orders, and a mart reads the orders")
    dim = "models/marts/core/dim_customers.sql"
    dim_original = project.edit(dim, "    is_current and not is_test as is_reportable\nfrom versions\n",
                                "    is_current and not is_test as is_reportable,\n"
                                "    (select min(ordered_at) from {{ ref('stg_shop__orders') }} as orders\n"
                                "     where orders.customer_id = versions.customer_id) as first_order_at\n"
                                "from versions\n")
    yml = "models/marts/_marts__models.yml"
    yml_original = project.edit(yml, "        description: True for a customer that counts in reports; false for test"
                                     " accounts and deleted customers.\n",
                                "        description: True for a customer that counts in reports; false for test"
                                " accounts and deleted customers.\n"
                                "      - name: first_order_at\n"
                                "        description: When the customer placed their first order; null before it.\n")
    daily = "models/marts/finance/daily_revenue.sql"
    project.write(daily, "select cast(ordered_at as date) as order_date, sum(amount) as revenue\n"
                         "from {{ ref('stg_shop__orders') }}\ngroup by 1\n")
    project.write("models/marts/finance/_daily_revenue.yml",
                  "models:\n  - name: daily_revenue\n"
                  "    description: One row per day, with the revenue of every order placed that day.\n"
                  "    columns:\n"
                  "      - name: order_date\n        description: The day the orders were placed.\n"
                  "      - name: revenue\n        description: Sum of order amounts in yen.\n")
    code, output = project.dbt("build", "--select", "dim_customers", "daily_revenue")
    check(code == 0, f"dim_customers with first_order_at and daily_revenue build (got {code})")
    if code != 0:
        print(output[-2000:])
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check("daily_revenue" not in output and "BYPASSES_DIMENSION model.model_shop.customers_by_segment reads "
                                           "model.model_shop.stg_shop__customers" in output,
          "daily_revenue, which reads stg_shop__orders, is not reported; customers_by_segment still is")
    project.restore(relative, original)
    project.dbt("build", "--select", "customers_by_segment")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 0 and "0 finding(s)" in output,
          "with customers_by_segment reading the dimension again, the check exits 0 with 0 findings")

    step("conformed: a conformed dimension without its entity, and with a wrong one")
    project.edit(yml, "      meta: {conformed: true, entity: [shop.customers]}\n    columns:\n      - name: customer_id\n"
                      "        description: \"{{ doc('customer_id') }}\"\n        data_tests: [unique, not_null]",
                 "      meta: {conformed: true}\n    columns:\n      - name: customer_id\n"
                 "        description: \"{{ doc('customer_id') }}\"\n        data_tests: [unique, not_null]")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 1 and "NO_ENTITY model.model_shop.dim_customers is conformed but its meta has no entity" in output,
          "the check exits 1 with NO_ENTITY for dim_customers")
    project.edit(yml, "      meta: {conformed: true}\n    columns:\n      - name: customer_id\n"
                      "        description: \"{{ doc('customer_id') }}\"\n        data_tests: [unique, not_null]",
                 "      meta: {conformed: true, entity: [shop.customer]}\n    columns:\n      - name: customer_id\n"
                 "        description: \"{{ doc('customer_id') }}\"\n        data_tests: [unique, not_null]")
    project.dbt("docs", "generate")
    code, output = project.conventions()
    check(code == 1 and "ENTITY_NOT_UPSTREAM model.model_shop.dim_customers declares entity shop.customer," in output,
          "the check exits 1 with ENTITY_NOT_UPSTREAM for a misspelled entity")

    project.restore(yml, yml_original)
    project.restore(dim, dim_original)
    project.remove(daily)
    project.remove("models/marts/finance/_daily_revenue.yml")
    project.drop("daily_revenue")
    code, _ = project.dbt("build", "--select", "dim_customers")
    check(code == 0, f"restored: dim_customers builds without first_order_at (got {code})")
    project.dbt("docs", "generate")


def day2(project):
    step("type 2, day 2: c1 moves from smb to enterprise")
    project.change("c1", "2026-11-02 09:00:00", segment="enterprise")
    project.order("o20", "c1", "2026-11-02 12:00:00", 500)
    code, output = project.dbt("build")
    check(code == 0, f"dbt build exits 0 (got {code})")
    rows = history(project, "c1")
    check([r["segment"] for r in rows] == ["smb", "enterprise"]
          and str(rows[0]["dbt_valid_to"]) == "2026-11-02 09:00:00" and rows[0]["dbt_valid_to"] == rows[1]["dbt_valid_from"]
          and rows[1]["dbt_valid_to"] is None,
          f"c1 has two versions; the first ends where the second starts, at the source's updated_at: {rows}")
    check(scd2(project, SNAP) == [], "scd2-checks.sql on the snapshot returns no row")
    orders = {r["order_id"]: r["segment_at_order"] for r in project.query("select * from prod.fct_orders")}
    check(orders.get("o10") == "smb" and orders.get("o20") == "enterprise",
          f"fct_orders keeps o10 in smb and puts o20 in enterprise: {orders}")
    point = {r["segment"]: float(r["revenue"]) for r in project.query("select * from prod.revenue_by_segment")}
    current = {r["segment"]: float(r["revenue"]) for r in project.query(
        "select c.segment, sum(o.amount) as revenue from prod.fct_orders o"
        " join prod.dim_customers c using (customer_id) where c.is_reportable group by 1")}
    check(point.get("smb") == 300.0 and current.get("smb") == 200.0 and current.get("enterprise") == 600.0,
          f"joined at the time of the order, smb earned {point.get('smb')}; joined to the current dimension, "
          f"smb earned {current.get('smb')} and enterprise {current.get('enterprise')}: the past is restated")


def day3(project):
    step("type 2, day 3: c2 changes twice between snapshot runs; c3 changes without updated_at")
    project.change("c2", "2026-11-03 09:00:00", segment="mid")
    project.change("c2", "2026-11-03 15:00:00", segment="enterprise")
    project.change("c3", country="ca")
    started = datetime.now(timezone.utc).replace(tzinfo=None)
    code, output = project.dbt("build")
    check(code == 0, f"dbt build exits 0 (got {code})")
    rows = history(project, "c2")
    check([r["segment"] for r in rows] == ["smb", "enterprise"],
          f"c2 has two versions, smb and enterprise; mid never reached the snapshot: {[r['segment'] for r in rows]}")
    rows = history(project, "c3")
    dim = project.query("select country from prod.stg_shop__customers where customer_id = 'c3'")[0]["country"]
    check(len(rows) == 1 and rows[0]["country"] == "us" and dim == "CA",
          f"the timestamp snapshot keeps one version of c3 with country us; the source says {dim}")
    rows = history(project, "c3", CHECK_SNAP)
    check([r["country"] for r in rows] == ["us", "ca"] and rows[1]["dbt_valid_from"] >= started,
          f"the check snapshot records c3's move to ca, valid from the time the snapshot ran "
          f"({rows[1]['dbt_valid_from'] if len(rows) > 1 else None}, run started {started}), not when it changed")
    check(scd2(project, SNAP) == [] and scd2(project, CHECK_SNAP) == [],
          "scd2-checks.sql returns no row on either snapshot")


def day4(project):
    step("type 2, day 4: c4 is deleted from the source")
    project.order("o40", "c4", "2026-11-01 13:00:00", 400)
    code, _ = project.dbt("build")
    check(code == 0, "an order of c4 built before the delete")
    project.execute("delete from raw.customers where customer_id = 'c4'")
    started = datetime.now(timezone.utc).replace(tzinfo=None)
    code, output = project.dbt("build")
    check(code == 0, f"dbt build exits 0 after the delete (got {code})")
    rows = history(project, "c4")
    ignored = history(project, "c4", IGNORE_SNAP)
    check(len(rows) == 1 and rows[0]["dbt_valid_to"] is not None and rows[0]["dbt_valid_to"] >= started,
          f"with hard_deletes: invalidate, c4's version is closed at the time the snapshot ran "
          f"({rows[0]['dbt_valid_to'] if rows else None}, run started {started}), not when it was deleted")
    check(len(ignored) == 1 and ignored[0]["dbt_valid_to"] is None,
          "with hard_deletes left at ignore, c4 stays current in the snapshot")
    dim = project.query("select is_deleted, is_reportable from prod.dim_customers where customer_id = 'c4'")
    check(dim == [{"is_deleted": True, "is_reportable": False}],
          f"dim_customers keeps c4 as a deleted, non-reportable customer: {dim}")

    step("type 2, day 4: a dimension built from the current source instead")
    relative = "models/marts/core/dim_customers.sql"
    original = (project.root / relative).read_text()
    project.write(relative, "select customer_id, segment, country, is_test, false as is_deleted,\n"
                            "    not is_test as is_reportable\n"
                            "from {{ ref('stg_shop__customers') }}\n")
    code, output = project.dbt("build", "--select", "dim_customers+")
    failed = [line for line in output.splitlines() if "FAIL" in line and "relationships" in line]
    check(code == 1 and any("fct_orders_customer_id" in line for line in failed),
          f"dbt build exits {code}: the relationships test from fct_orders to dim_customers fails on c4's order")
    for line in failed[:3]:
        print(f"  | {line.strip()}")
    project.restore(relative, original)
    code, _ = project.dbt("build")
    check(code == 0, "restored: dbt build exits 0")


def duplicate(project):
    step("type 2: a key the source sends twice")
    project.execute("insert into raw.customers values ('c1', 'mid', 'jp', false, '2026-11-05 09:00:00')")
    project.execute("update raw.customers set updated_at = '2026-11-05 09:00:00', segment = 'smb'"
                    " where customer_id = 'c1' and segment = 'enterprise'")
    code, output = project.dbt("build", "--select", "+snap_shop__customers")
    skipped = "SKIP" in output and "snap_shop__customers" in output
    check(code == 1 and "source_unique_shop_customers_customer_id" in output and skipped,
          f"dbt build exits {code}: the source's unique test fails and the snapshot is skipped")
    code, output = project.dbt("snapshot", "--select", "snap_shop__customers")
    current = project.query(f"select segment from {SNAP} where customer_id = 'c1' and dbt_valid_to is null"
                            " order by segment")
    print(f"  | dbt snapshot exit {code}; c1 current rows: {current}")
    found = scd2(project, SNAP)
    problems = {r["problem"] for r in found if r["history_key"] == "c1"}
    check(code == 0 and len(current) >= 2 and {"more than one current row", "overlapping ranges"} <= problems,
          f"dbt snapshot alone exits {code} and leaves {len(current)} current rows for c1; scd2-checks.sql reports it: {found}")
    return code


def partitions(project):
    step("partitions: partition-profile.sql on the orders and on a feed with bad dates")
    row = project.query(fill("partition-profile.sql", {"table": "prod.fct_orders", "column": "ordered_at"}))[0]
    check(row["row_count"] == 6 and row["days"] == 2 and row["months"] == 1 and row["null_rows"] == 0
          and row["out_of_range_rows"] == 0 and str(row["first_day"]) == "2026-11-01",
          f"fct_orders: {row}")
    project.execute("create table raw.events as select * from (values"
                    " (timestamp '2026-11-01 10:00:00'), (timestamp '2026-11-01 11:00:00'),"
                    " (timestamp '2026-12-15 10:00:00'), (null), (timestamp '1900-01-01 00:00:00')) as t(event_at)")
    row = project.query(fill("partition-profile.sql", {"table": "raw.events", "column": "event_at"}))[0]
    check(row["row_count"] == 5 and row["null_rows"] == 1 and row["days"] == 3 and row["months"] == 3
          and row["busiest_day_rows"] == 2 and row["out_of_range_rows"] == 1,
          f"events: one null row, one row in 1900 outside the range, 3 days in 3 months: {row}")


def skill_quotes():
    step("the skill quotes what this run printed")
    quotes = [
        "LAYER model.model_shop.revenue_by_segment (marts) reads source.model_shop.shop.orders (source)",
        "LAYER model.model_shop.stg_shop__orders (staging) reads model.model_shop.stg_shop__customers (staging)",
        "LAYER model.model_shop.int_orders__segment_at_order (intermediate) reads "
        "snapshot.model_shop.snap_shop__customers (snapshot)",
        "NO_LAYER model.model_shop.order_counts is not under staging/, intermediate/, or marts/",
        "NAMING model.model_shop.shop_order_ids is in staging and does not start with stg_ or base_",
        "LAYER model.model_shop.customer_countries (marts) reads model.model_shop.base_shop__customers (base)",
        "NO_ENTITY model.model_shop.dim_customers is conformed but its meta has no entity",
        "ENTITY_NOT_UPSTREAM model.model_shop.dim_customers declares entity shop.customer, which it is not built from",
        "built with `dbt build --select` (exit 0)",
        "`INVALID_JSON`",
        "UNDESCRIBED_MODEL model.model_shop.customers_by_segment",
        "NO_GRAIN model.model_shop.revenue_by_segment: the description does not say \"one row per ...\"",
        "UNDESCRIBED_COLUMN model.model_shop.fct_orders.tax",
        "BYPASSES_DIMENSION model.model_shop.customers_by_segment reads model.model_shop.stg_shop__customers, "
        "built from the same source as the conformed model.model_shop.dim_customers, "
        "model.model_shop.dim_customers_history: read the dimension instead",
        "the first ending at `2026-11-02 09:00:00`",
        "`source_unique_shop_customers_customer_id`",
        "smb 300; joined to the current dimension instead, smb 200 and enterprise 600",
        "counted 5 customers against the dimension's 4",
        "`null_rows` 1, `out_of_range_rows` 1, `days` 3, `months` 3",
    ]
    for quote in quotes:
        check(says(quote), f"SKILL.md says: {quote[:90]}")
    template = fill("scd2-checks.sql", {"history": "{{ ref('snap_shop__customers') }}", "key": "customer_id",
                                        "valid_from": "dbt_valid_from", "valid_to": "dbt_valid_to",
                                        "is_current": "valid_to is null"})
    shipped = (FIXTURE / "tests/assert_snap_shop__customers_scd2.sql").read_text()
    check(shipped == template, "the fixture's singular test is scd2-checks.sql filled, unedited")


def main():
    project = Project()
    add_variant_snapshots(project)

    step("day 1: snapshot and build")
    for n, (customer, amount) in enumerate([("c1", 100), ("c2", 200), ("c3", 300), ("c5", 999)]):
        project.order(f"o1{n}", customer, f"2026-11-01 1{n}:00:00", amount)
    code, output = project.dbt("build")
    check(code == 0, f"dbt build exits 0 (got {code})")
    if code != 0:
        print(output[-4000:])
        return finish()
    code, output = project.dbt("docs", "generate")
    check(code == 0, f"dbt docs generate exits 0 (got {code})")
    code, output = project.conventions()
    check(code == 0 and "0 finding(s)" in output, "check_conventions.py exits 0 with 0 findings on the shipped project")

    layers(project)
    descriptions(project)
    packages(project)
    conformed(project)
    day2(project)
    day3(project)
    day4(project)
    partitions(project)
    duplicate(project)
    skill_quotes()
    return finish()


if __name__ == "__main__":
    sys.exit(main())
