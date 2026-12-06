"""Run data-protection's classification check, keyed hash, and erasure
procedure on a synthetic dbt project.

The protect-shop fixture is a dbt-duckdb project whose prod target is one
DuckDB file. The script loads raw customers and orders, builds the models and
the snapshot, and asserts what the skill says:

  classification   the shipped project passes the check; a column added in SQL
                   without YAML is UNCLASSIFIED (the manifest alone does not
                   list it, the catalog does); a personal column in a broad
                   model and a sensitive one in an analysts' model are
                   EXPOSED; a missing or misspelled audience is reported; a
                   declared model that was not built is NOT_IN_CATALOG;
                   missing artifacts and an empty catalog exit 2
  keyed hash       an unkeyed sha256 of an email is reversed by hashing a list
                   of candidate emails; the keyed token matches none of them,
                   and the key is not in the compiled SQL
  erasure          after the person's source rows are deleted, a rebuild
                   clears table models but the incremental model and the
                   snapshot keep the rows; --full-refresh (on a copy of the
                   warehouse) clears the incremental model and not the
                   snapshot; deleting by key from the incremental model and
                   the snapshot removes the rows the rebuild left, and the
                   next run does not bring them back

Run inside the image built from tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/protect_scenarios.py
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
FIXTURE = REPO / "tests/fixtures/protect-shop"
SKILL = REPO / "plugins/dstack/skills/data-protection"
CHECK = SKILL / "references/check_classification.py"
WORK = Path(tempfile.mkdtemp(prefix="protect-"))
os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

HASH_KEY = "k3y-for-tests-only-7f1c"
ERASED = "c2"

failures = []
skill_text = (SKILL / "SKILL.md").read_text()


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


class Project:
    def __init__(self):
        self.root = WORK / "protect-shop"
        shutil.copytree(FIXTURE, self.root)
        self.db = self.root / "warehouse.duckdb"
        self.env = {**os.environ, "DBT_PROFILES_DIR": str(self.root), "PROTECT_DB": str(self.db)}
        with duckdb.connect(str(self.db)) as con:
            con.execute("create schema raw")
            con.execute("create schema secrets")
            con.execute("create table raw.customers (customer_id varchar, email varchar, full_name varchar,"
                        " country varchar, birth_date date, _loaded_at timestamp)")
            con.execute("create table raw.orders (order_id varchar, customer_id varchar, amount integer,"
                        " ordered_at timestamp, _loaded_at timestamp)")
            con.execute("create table secrets.pii_key (hash_key varchar)")
            con.execute("insert into secrets.pii_key values (?)", [HASH_KEY])
            con.executemany("insert into raw.customers values (?, ?, ?, ?, ?, ?)", [
                (f"c{n}", f"Person{n}@Example.com", f"Person {n}", ("JP", "US", "DE")[n % 3],
                 f"19{70 + n}-0{1 + n % 9}-1{n % 9}", "2026-11-01 00:00:00") for n in range(1, 6)])
        self.load_orders(day=1)

    def load_orders(self, day, skip=()):
        rows = [(f"o{day:02d}{n}", f"c{1 + n % 5}", 10 * (n + day), f"2026-11-{day:02d} 0{n}:00:00",
                 f"2026-11-{day:02d} 0{n}:30:00") for n in range(6)]
        rows = [r for r in rows if r[1] not in skip]
        with duckdb.connect(str(self.db)) as con:
            con.executemany("insert into raw.orders values (?, ?, ?, ?, ?)", rows)

    def dbt(self, *args):
        result = subprocess.run(["dbt", "--no-use-colors", *args], cwd=self.root, env=self.env,
                                capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr

    def classification(self):
        result = subprocess.run([sys.executable, str(CHECK), str(self.root)], capture_output=True, text=True)
        output = result.stdout + result.stderr
        print("  | " + "\n  | ".join(output.strip().splitlines()), flush=True)
        return result.returncode, output

    def execute(self, sql, params=None):
        with duckdb.connect(str(self.db)) as con:
            return con.execute(sql, params or []).fetchall()

    def deleted(self, sql, params=None):
        """Run a DELETE and return how many rows it removed."""
        return self.execute(sql, params)[0][0]

    def query(self, sql):
        with duckdb.connect(str(self.db), read_only=True) as con:
            cursor = con.execute(sql)
            names = [d[0] for d in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]

    def edit(self, relative, old, new):
        path = self.root / relative
        text = path.read_text()
        assert old in text, (relative, old)
        path.write_text(text.replace(old, new))
        return text

    def restore(self, relative, text):
        (self.root / relative).write_text(text)


def table_of(project, name):
    rows = project.query(f"select table_schema from information_schema.tables where table_name = '{name}'")
    assert len(rows) == 1, (name, rows)
    return f"{rows[0]['table_schema']}.{name}"


def proof(project):
    """erasure-proof.sql filled with every table that held the person."""
    tables = [("raw.customers", "customer_id"), ("raw.orders", "customer_id"),
              (table_of(project, "stg_customers"), "customer_id"), (table_of(project, "stg_orders"), "customer_id"),
              (table_of(project, "fct_orders"), "customer_id"), (table_of(project, "dim_customers"), "customer_id"),
              (table_of(project, "snap_customers"), "customer_id")]
    remaining = "\n  union all\n  ".join(
        f"select '{name}' as table_name, count(*) as remaining_rows from {name} where {key} in ('{ERASED}')"
        for name, key in tables)
    rows = project.query(fill("erasure-proof.sql", {"remaining": remaining}))
    return {r["table_name"].split(".")[-1]: (r["remaining_rows"], r["ok"]) for r in rows}


def main():
    project = Project()

    step("build: models and the snapshot")
    code, output = project.dbt("build")
    check(code == 0, f"dbt build exits 0 (got {code})")
    if code != 0:
        print(output[-3000:])
        return

    step("classification: the shipped project passes")
    code, output = project.dbt("docs", "generate")
    check(code == 0, f"dbt docs generate exits 0 (got {code})")
    code, output = project.classification()
    check(code == 0 and "0 finding(s)" in output, "check_classification.py exits 0 with 0 findings")

    step("classification: a column added in SQL without YAML")
    original = project.edit("models/marts/dim_customers.sql", "    c.country\n", "    c.country,\n    c.full_name\n")
    code, _ = project.dbt("build", "--select", "dim_customers")
    check(code == 0, "dbt build of dim_customers with full_name exits 0: dbt does not require YAML for a column")
    project.dbt("docs", "generate")
    manifest = json.loads((project.root / "target/manifest.json").read_text())
    catalog = json.loads((project.root / "target/catalog.json").read_text())
    node = "model.protect_shop.dim_customers"
    in_manifest = "full_name" in manifest["nodes"][node]["columns"]
    in_catalog = "full_name" in {c.lower() for c in catalog["nodes"][node]["columns"]}
    check(not in_manifest and in_catalog, f"manifest lists full_name: {in_manifest}; catalog lists it: {in_catalog}")
    code, output = project.classification()
    check(code == 1 and "UNCLASSIFIED model.protect_shop.dim_customers.full_name" in output,
          "the check exits 1 and names UNCLASSIFIED model.protect_shop.dim_customers.full_name")
    project.restore("models/marts/dim_customers.sql", original)
    project.dbt("build", "--select", "dim_customers")

    step("classification: an unknown class and a declared column that was not built")
    original_yml = project.edit("models/schema.yml",
                                "      - name: email_token\n        config:\n",
                                "      - name: phone\n        config:\n          meta: {classification: personal}\n"
                                "      - name: email_token\n        config:\n")
    project.edit("models/schema.yml", "  - name: dim_customers\n    config:\n      meta: {audience: analysts}\n"
                 "    columns:\n      - name: customer_id\n        config:\n          meta: {classification: personal}",
                 "  - name: dim_customers\n    config:\n      meta: {audience: analysts}\n"
                 "    columns:\n      - name: customer_id\n        config:\n          meta: {classification: secret}")
    project.dbt("docs", "generate")
    code, output = project.classification()
    check(code == 1 and "UNKNOWN_CLASS model.protect_shop.dim_customers.customer_id classification=secret" in output
          and "NOT_BUILT model.protect_shop.dim_customers.phone" in output,
          "the check names UNKNOWN_CLASS for customer_id and NOT_BUILT for phone")
    project.restore("models/schema.yml", original_yml)

    step("classification: a personal column in a broad model, classified honestly")
    original_sql = project.edit("models/marts/country_daily_sales.sql", "    sum(o.amount) as revenue\n",
                                "    sum(o.amount) as revenue,\n    max(o.customer_id) as top_customer\n")
    original_yml = project.edit("models/schema.yml",
                                "      - name: revenue\n        config:\n          meta: {classification: internal}\n",
                                "      - name: revenue\n        config:\n          meta: {classification: internal}\n"
                                "      - name: top_customer\n        config:\n          meta: {classification: personal}\n")
    project.dbt("build", "--select", "country_daily_sales")
    project.dbt("docs", "generate")
    code, output = project.classification()
    check(code == 1 and "EXPOSED model.protect_shop.country_daily_sales.top_customer classification=personal "
          "audience=broad" in output, "the check exits 1 and names EXPOSED ...country_daily_sales.top_customer")
    project.restore("models/marts/country_daily_sales.sql", original_sql)
    project.restore("models/schema.yml", original_yml)
    project.dbt("build", "--select", "country_daily_sales")

    step("classification: a sensitive column in an analysts' model, a missing and a misspelled audience")
    original_yml = project.edit("models/schema.yml",
                                "      - name: email_token\n        config:\n          # A keyed hash is pseudonymous,"
                                " not anonymous: still personal.\n          meta: {classification: personal}\n"
                                "      - name: country\n        config:\n          meta: {classification: internal}\n",
                                "      - name: email_token\n        config:\n          # A keyed hash is pseudonymous,"
                                " not anonymous: still personal.\n          meta: {classification: personal}\n"
                                "      - name: country\n        config:\n          meta: {classification: sensitive}\n")
    project.edit("models/schema.yml", "  - name: fct_orders\n    config:\n      meta: {audience: analysts}\n",
                 "  - name: fct_orders\n")
    project.edit("models/schema.yml", "meta: {audience: broad}", "meta: {audience: Broad}")
    project.dbt("docs", "generate")
    code, output = project.classification()
    check(code == 1 and "EXPOSED model.protect_shop.dim_customers.country classification=sensitive audience=analysts"
          in output, "the check names EXPOSED ...dim_customers.country classification=sensitive audience=analysts")
    check("NO_AUDIENCE model.protect_shop.fct_orders" in output, "the check names NO_AUDIENCE for fct_orders")
    check("UNKNOWN_AUDIENCE model.protect_shop.country_daily_sales audience=Broad" in output,
          "the check names UNKNOWN_AUDIENCE for country_daily_sales audience=Broad")
    project.restore("models/schema.yml", original_yml)

    step("classification: a declared model that was not built, and an empty catalog")
    (project.root / "models/marts/unbuilt_mart.sql").write_text("select 1 as n\n")
    code, _ = project.dbt("docs", "generate")
    check(code == 0, f"dbt docs generate exits 0 with an unbuilt model (got {code})")
    catalog = json.loads((project.root / "target/catalog.json").read_text())
    check("model.protect_shop.unbuilt_mart" not in catalog["nodes"], "the catalog does not list the unbuilt model")
    code, output = project.classification()
    check(code == 1 and "NOT_IN_CATALOG model.protect_shop.unbuilt_mart" in output,
          "the check exits 1 and names NOT_IN_CATALOG model.protect_shop.unbuilt_mart")
    (project.root / "models/marts/unbuilt_mart.sql").unlink()
    project.dbt("docs", "generate")
    code, _ = project.classification()
    check(code == 0, "after the reverts the check passes again")
    catalog_path = project.root / "target/catalog.json"
    full_catalog = catalog_path.read_text()
    catalog_path.write_text(json.dumps({**json.loads(full_catalog), "nodes": {}, "sources": {}}))
    code, output = project.classification()
    check(code == 2 and "EMPTY_CATALOG" in output, "with an empty catalog the check exits 2 (EMPTY_CATALOG)")
    catalog_path.write_text(full_catalog)
    (project.root / "target/catalog.json").unlink()
    code, output = project.classification()
    check(code == 2 and "MISSING" in output, "without catalog.json the check exits 2")

    step("keyed hash: unkeyed sha256 is reversible by a candidate list, the keyed token is not")
    candidates = [f"person{n}@example.com" for n in range(0, 50)]
    project.execute("create table main.candidates (email varchar)")
    project.execute("insert into main.candidates select unnest(?)", [candidates])
    dim = table_of(project, "dim_customers")
    unkeyed = project.query(
        f"select count(*) as n from (select sha256(email) as token from {table_of(project, 'stg_customers')}) as t "
        "inner join main.candidates as c on t.token = sha256(c.email)")[0]["n"]
    keyed = project.query(
        f"select count(*) as n from {dim} as d inner join main.candidates as c on d.email_token = sha256(c.email)")[0]["n"]
    with_key = project.query(
        f"select count(*) as n from {dim} as d inner join main.candidates as c "
        f"on d.email_token = sha256('{HASH_KEY}' || c.email)")[0]["n"]
    check(unkeyed == 5, f"unkeyed sha256: all 5 emails found from 50 candidates (got {unkeyed})")
    check(keyed == 0, f"keyed token: 0 emails found without the key (got {keyed})")
    check(with_key == 5, f"with the key the same 50 candidates find all 5 (got {with_key}): the key is the secret")
    compiled = next((project.root / "target/compiled").rglob("dim_customers.sql")).read_text()
    check(HASH_KEY not in compiled, "the key is not in dim_customers' compiled SQL")

    step("erasure: change c2's email so the snapshot holds two versions")
    project.execute("update raw.customers set email = 'person2.new@example.com', "
                    "_loaded_at = timestamp '2026-11-02 00:00:00' where customer_id = ?", [ERASED])
    project.load_orders(day=2)
    code, _ = project.dbt("build")
    check(code == 0, "dbt build after the change exits 0")
    snap = table_of(project, "snap_customers")
    versions = project.query(f"select count(*) as n from {snap} where customer_id = '{ERASED}'")[0]["n"]
    check(versions == 2, f"the snapshot holds 2 versions of {ERASED} (got {versions})")

    step("erasure, naive: delete the source rows and rebuild")
    project.execute("delete from raw.customers where customer_id = ?", [ERASED])
    project.execute("delete from raw.orders where customer_id = ?", [ERASED])
    code, _ = project.dbt("build")
    check(code == 0, "dbt build after the source delete exits 0")
    naive = proof(project)
    print(f"  remaining: {naive}")
    check(all(naive[t][0] == 0 for t in ("customers", "orders", "stg_customers", "stg_orders", "dim_customers")),
          "sources and table models hold no row for the person")
    check(naive["fct_orders"][0] > 0 and naive["fct_orders"][1] == 0,
          f"the incremental fct_orders still holds {naive['fct_orders'][0]} of the person's orders")
    check(naive["snap_customers"][0] == 2 and naive["snap_customers"][1] == 0,
          "the snapshot still holds both versions (hard_deletes defaults to ignore)")

    step("erasure: --full-refresh, on a copy of the warehouse, clears the incremental model, not the snapshot")
    saved = WORK / "before-full-refresh.duckdb"
    shutil.copyfile(project.db, saved)
    code, _ = project.dbt("build", "--full-refresh")
    check(code == 0, "dbt build --full-refresh exits 0")
    refreshed = proof(project)
    print(f"  remaining: {refreshed}")
    check(refreshed["fct_orders"][0] == 0, "fct_orders holds no row after --full-refresh")
    check(refreshed["snap_customers"][0] == 2, "the snapshot still holds both versions after --full-refresh")
    shutil.copyfile(saved, project.db)
    restored = proof(project)
    check(restored == naive, f"the warehouse is back to the state before --full-refresh: {restored}")

    step("erasure: delete by key from the incremental model and the snapshot, then the next run")
    from_fct = project.deleted(f"delete from {table_of(project, 'fct_orders')} where customer_id = ?", [ERASED])
    check(from_fct == naive["fct_orders"][0] and from_fct > 0,
          f"delete by key removed {from_fct} rows from the incremental fct_orders (it held {naive['fct_orders'][0]})")
    from_snap = project.deleted(f"delete from {snap} where customer_id = ?", [ERASED])
    check(from_snap == 2, f"delete by key removed {from_snap} rows from the snapshot (both versions)")
    done = proof(project)
    print(f"  remaining: {done}")
    check(all(ok == 1 for _, ok in done.values()), "erasure-proof.sql: ok 1 in every table")
    project.load_orders(day=3, skip=(ERASED,))
    code, _ = project.dbt("build")
    after = proof(project)
    check(code == 0 and all(ok == 1 for _, ok in after.values()),
          f"the next load and build bring nothing back (exit {code}): {after}")

    step("erasure: a source that was not told sends the key again")
    project.load_orders(day=4)
    code, _ = project.dbt("build")
    back = proof(project)
    print(f"  remaining: {back}")
    check(code == 0 and back["orders"][0] == 1 and back["fct_orders"][0] == 1,
          "one new order for the person lands in raw.orders and fct_orders on the next build")

    step("the skill states what ran")
    check(says("UNCLASSIFIED model.protect_shop.dim_customers.full_name"), "SKILL.md quotes the UNCLASSIFIED line")
    check(says("EXPOSED model.protect_shop.country_daily_sales.top_customer"), "SKILL.md quotes the EXPOSED line")
    check(says("all 5 of 5 emails", "50 candidate"), "SKILL.md states the unkeyed hash result")
    check(says("`--full-refresh` cleared the incremental model and left both snapshot rows"),
          "SKILL.md states the full-refresh result")
    check(says("deleting by key removed those 2 orders from `fct_orders` and both versions from the snapshot"),
          "SKILL.md states the delete-by-key result")
    check(says("EXPOSED model.protect_shop.dim_customers.country classification=sensitive audience=analysts",
               "NOT_IN_CATALOG model.protect_shop.unbuilt_mart"), "SKILL.md quotes the new findings")
    check(says("the next delivery brought one of the person's orders back"), "SKILL.md states the re-sent key result")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    if failures:
        print(f"\n{len(failures)} failure(s):")
        for message in failures:
            print(f"  - {message}")
        sys.exit(1)
    print("\nall protect scenarios passed")
