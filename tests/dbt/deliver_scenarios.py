"""Run data-delivery's environments, CI and deploy workflows, versioning, and retirement on a synthetic dbt
project.

The deliver-shop project is the dbt-shop fixture's models and seeds (with fct_orders' fan-out fixed, so the
generated verify-dbt-shop skill passes on it) plus tests/fixtures/deliver-shop/profiles.yml: dev, ci, stg, and
prod targets in their own DuckDB files, with production attached read-only to the ci target. The script asserts what the
skill says:

  environments   the schema each target resolves to with dbt's default generate_schema_name, with an override
                 that drops the target schema (dev and ci then resolve to production's schema), and with
                 generate_schema_name_for_env; the ci target cannot write production; a missing env_var names
                 the variable
  secrets        a DBT_ENV_SECRET_ variable is refused outside profiles.yml; in profiles.yml it is printed as
                 ***** and written to no artifact
  CI workflow    references/dbt-ci.yml's run steps, executed in order as GitHub Actions would (bash -e, a failed
                 step skips the rest except `if: always()`), with a stand-in gcloud that maps gs:// to a local
                 directory; uses: steps and the pip install step are skipped. An unchanged PR, a change to one
                 mart (built alone in ci_pr_7, parents read from production), a fan-out that passes every dbt
                 test (the verify step fails it), a removed column (the build fails; with the approval label it
                 passes), and a column removed from the SQL alone (fails with and without the label). The CI
                 schemas are dropped every time, and drop_ci_schemas refuses any target but ci.
  deploy         references/dbt-deploy.yml the same way: the first deploy builds everything, a manifest fetch
                 that fails for another reason (or an unset bucket) fails the job, a merge builds only what changed, a failed deploy publishes no manifest so the next deploy selects it again, and a
                 revert rebuilds production's numbers
  versions       converting a contracted model to versions is a breaking change to dbt; a prerelease v2 beside
                 v1, deprecation warnings, bumping latest_version, deleting v1 before and after its
                 deprecation_date, and the v1 table dbt leaves behind going stale
  retirement     orphans.sql lists the relations no node builds; an exposure blocks deleting the model it reads

Run inside the image built from tests/dbt/Dockerfile, from the repository root:
  python tests/dbt/deliver_scenarios.py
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
import yaml

REPO = Path(__file__).resolve().parents[2]
SHOP = REPO / "tests/fixtures/dbt-shop"
FIXTURE = REPO / "tests/fixtures/deliver-shop"
SKILLS = REPO / "plugins/dstack/skills"
SKILL = SKILLS / "data-delivery"
REFS = SKILL / "references"
WORK = Path(tempfile.mkdtemp(prefix="deliver-"))
os.environ["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"

PR = "7"
CI_SCHEMA = f"ci_pr_{PR}"
APPROVED_EXPR = "contains(github.event.pull_request.labels.*.name, 'contract-break-approved')"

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


def plain(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def fill(template, values):
    sql = (REFS / template).read_text()
    for key, value in values.items():
        assert "{{" + key + "}}" in sql, (template, key)
        sql = sql.replace("{{" + key + "}}", value)
    assert not re.search(r"\{\{\w+\}\}", sql), template
    return sql


class Project:
    """A working copy of deliver-shop with its three DuckDB files, a fake bucket, and a stand-in gcloud."""

    def __init__(self, name):
        self.base = WORK / name
        self.root = self.base / "deliver-shop"
        self.root.mkdir(parents=True)
        for part in ["dbt_project.yml", "models", "seeds"]:
            src = SHOP / part
            (shutil.copytree if src.is_dir() else shutil.copy)(src, self.root / part)
        shutil.copy(SHOP / "scenarios/1-test-first/fct_orders.sql", self.root / "models/marts/fct_orders.sql")
        shutil.copy(FIXTURE / "profiles.yml", self.root / "profiles.yml")
        (self.root / "macros").mkdir()
        shutil.copy(REFS / "drop_ci_schemas.sql", self.root / "macros")
        shutil.copytree(SKILLS / "quality-watch/references/example/verify-dbt-shop",
                        self.root / ".claude/skills/verify-dbt-shop")
        self.prod_db = self.base / "prod.duckdb"
        self.ci_db = self.base / "ci.duckdb"
        self.bucket = self.base / "gcs"
        shim = self.base / "bin"
        shim.mkdir()
        (shim / "gcloud").write_text(
            "#!/bin/sh\n"
            "# Stand-in for `gcloud storage cp SRC DST`: gs://<bucket>/<path> is $FAKE_GCS/<bucket>/<path>.\n"
            '[ "$1 $2" = "storage cp" ] || { echo "stand-in gcloud: only storage cp" >&2; exit 2; }\n'
            '[ -z "$FAKE_GCS_ERROR" ] || { echo "ERROR: (gcloud.storage.cp) $FAKE_GCS_ERROR" >&2; exit 1; }\n'
            'src=$(printf %s "$3" | sed "s#^gs://#$FAKE_GCS/#"); dst=$(printf %s "$4" | sed "s#^gs://#$FAKE_GCS/#")\n'
            '[ -f "$src" ] || { printf "ERROR: (gcloud.storage.cp) The following URLs matched no objects or files:\\n%s\\n" "$3" >&2; exit 1; }\n'
            'mkdir -p "$(dirname "$dst")" && cp "$src" "$dst"\n')
        (shim / "gcloud").chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{shim}:{os.environ['PATH']}",
            "FAKE_GCS": str(self.bucket),
            "DBT_PROFILES_DIR": str(self.root),
            "DELIVER_PROD_DB": str(self.prod_db),
            "DELIVER_CI_DB": str(self.ci_db),
            "DBT_SHOP_DB": str(self.base / "dev.duckdb"),
        }
        self.state = self.bucket / "dbt-state/prod/manifest.json"
        self.runs = 0

    def path(self, relative):
        return self.root / relative

    def write(self, relative, text):
        self.path(relative).parent.mkdir(parents=True, exist_ok=True)
        self.path(relative).write_text(text)

    def edit(self, relative, old, new):
        text = self.path(relative).read_text()
        assert old in text, (relative, old)
        self.write(relative, text.replace(old, new))

    def dbt(self, *args, env=None):
        result = subprocess.run(["dbt", *args], cwd=self.root, env={**self.env, **(env or {})},
                                capture_output=True, text=True)
        return result.returncode, plain(result.stdout + result.stderr)

    def prod_rows(self, sql):
        with duckdb.connect(str(self.prod_db), read_only=True) as con:
            return con.execute(sql).fetchall()

    def schemas(self):
        with duckdb.connect(str(self.prod_db), read_only=True) as con:
            return [r[0] for r in con.execute(
                "select schema_name from information_schema.schemata where catalog_name = 'prod' order by 1").fetchall()]

    def prod_tables(self):
        return [r[0] for r in self.prod_rows(
            "select table_name from information_schema.tables where table_catalog = 'prod' "
            "and table_schema = 'analytics' order by 1")]

    def ci_schemas(self):
        if not self.ci_db.exists():
            return []
        with duckdb.connect(str(self.ci_db), read_only=True) as con:
            return [r[0] for r in con.execute(
                "select schema_name from information_schema.schemata where catalog_name = 'ci' "
                "and schema_name like 'ci_%' order by 1").fetchall()]

    # ---------------------------------------------------------------- the workflow templates, as Actions runs them
    def workflow(self, template, approved=False, bucket="dbt-state", gcloud_error=None):
        """Run the run: steps of a workflow template in order. Returns [(step name, outcome, output)]."""
        spec = yaml.safe_load((REFS / template).read_text())
        [job] = spec["jobs"].values()
        self.runs += 1
        expressions = {
            "github.run_id": str(1000 + self.runs),
            "github.run_attempt": "1",
            "github.event.pull_request.number": PR,
            "vars.DBT_STATE_BUCKET": bucket,
            "vars.DBT_CI_PROJECT": "ci-project",
            APPROVED_EXPR: "true" if approved else "false",
        }

        def expand(value):
            def one(match):
                expr = match.group(1).strip()
                assert expr in expressions, f"{template}: no value for ${{{{ {expr} }}}}"
                return expressions[expr]
            return re.sub(r"\$\{\{(.*?)\}\}", one, str(value))

        env = {**self.env, "GITHUB_SHA": "c0ffee1", **{k: expand(v) for k, v in job.get("env", {}).items()}}
        if gcloud_error:
            env["FAKE_GCS_ERROR"] = gcloud_error
        outcomes, failed = [], False
        for st in job["steps"]:
            name = st.get("name") or st.get("uses")
            if "uses" in st or st.get("id") == "install":
                outcomes.append((name, "skipped", ""))
                continue
            if failed and st.get("if") != "always()":
                outcomes.append((name, "not run", ""))
                continue
            script = st["run"].replace("verify-<pipeline>", "verify-dbt-shop")
            assert "${{" not in script, f"{template}: an expression inside run: ({name})"
            step_env = {**env, **{k: expand(v) for k, v in st.get("env", {}).items()}}
            result = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
                                    cwd=self.root, env=step_env, capture_output=True, text=True)
            out = plain(result.stdout + result.stderr)
            outcomes.append((name, "success" if result.returncode == 0 else f"failure ({result.returncode})", out))
            failed = failed or result.returncode != 0
        for name, outcome, out in outcomes:
            print(f"  | {outcome:12} {name}", flush=True)
        return outcomes

    def ci(self, approved=False):
        return Run(self.workflow("dbt-ci.yml", approved))

    def deploy(self, **kwargs):
        return Run(self.workflow("dbt-deploy.yml", **kwargs))

    def enable_awap(self):
        """Add what dbt-deploy-awap.yml needs: the macros, the gate script, and one input check."""
        shutil.copy(REFS / "awap_publish.sql", self.root / "macros")
        (self.root / "scripts").mkdir()
        shutil.copy(REFS / "awap_gate.py", self.root / "scripts")
        self.write("audit/input/raw_orders__rows.sql",
                   "-- Stand-in for an age check: the fixture's seeds carry no load time.\n"
                   "select count(*) as row_count,\n"
                   "  sum(case when shipping_fee is null then 1 else 0 end) as null_fees,\n"
                   "  case when count(*) > 0 and sum(case when shipping_fee is null then 1 else 0 end) = 0\n"
                   "    then 1 else 0 end as ok\n"
                   "from {{ ref('raw_orders') }}\n")

    def deploy_awap(self, **kwargs):
        shutil.rmtree(self.root / "awap-record", ignore_errors=True)  # a CI job starts with no record
        return Run(self.workflow("dbt-deploy-awap.yml", **kwargs))

    def record(self, run, name):
        """The audit record a run sent to the state bucket."""
        files = sorted(self.bucket.glob(f"dbt-state/prod/audit/c0ffee1/awap_{1000 + self.runs}_1/{name}.json"))
        return json.loads(files[0].read_text()) if files else None


class Run:
    def __init__(self, outcomes):
        self.outcomes = outcomes

    def outcome(self, prefix):
        [o] = [o for n, o, _ in self.outcomes if n.startswith(prefix)]
        return o

    def output(self, prefix):
        [o] = [out for n, _, out in self.outcomes if n.startswith(prefix)]
        return o

    @property
    def passed(self):
        return all(o in ("success", "skipped") for _, o, _ in self.outcomes)

    def built(self, prefix):
        """Model names the step started building, from dbt's START lines."""
        return sorted(set(re.findall(r"START sql \w+ model [\w.]*?\.(\w+) ", self.output(prefix))))

    def cleaned(self):
        return all(self.outcome(p) == "success" for p in ["Clean up the verify", "Drop the CI schemas"])

    def stopped_at(self):
        """The first step that failed, or None."""
        return next((n for n, o, _ in self.outcomes if o.startswith("failure")), None)


BUILD = "Build the changed models"
VERIFY = "Prove the numbers"
DEPLOY = "Build in production"
PUBLISH = "Publish the deployed manifest"


def revenue(project):
    return project.prod_rows("select sum(revenue) from analytics.fct_daily_revenue")[0][0]


# ==================================================================== environments
p = Project("env")
step("environments: the schema each target resolves to")


def schemas_by_target():
    found = {}
    for target in ["dev", "ci", "stg", "prod"]:
        code, out = p.dbt("ls", "--target", target, "-q", "--resource-type", "model", "--output", "json",
                          "--output-keys", "name", "schema", env={"DBT_CI_SCHEMA": CI_SCHEMA})
        assert code == 0, out
        rows = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
        found[target] = {r["name"]: r["schema"] for r in rows}
    return found


p.edit("dbt_project.yml", "    marts:\n      +materialized: table",
       "    marts:\n      +materialized: table\n      +schema: marts")
default = schemas_by_target()
print(f"  default: {default}")
check(default["dev"]["fct_orders"] == "dev_marts" and default["ci"]["fct_orders"] == f"{CI_SCHEMA}_marts"
      and default["stg"]["fct_orders"] == default["prod"]["fct_orders"] == "analytics_marts",
      "dbt's default prefixes a custom schema with the target's schema: dev_marts, ci_pr_7_marts, analytics_marts "
      "(stg and prod, each in its own database)")
p.write("macros/generate_schema_name.sql",
        "{% macro generate_schema_name(custom_schema_name, node) -%}\n"
        "  {{ custom_schema_name if custom_schema_name else target.schema }}\n{%- endmacro %}\n")
naive = schemas_by_target()
print(f"  override without the target: {naive}")
check(naive["dev"]["fct_orders"] == naive["ci"]["fct_orders"] == naive["stg"]["fct_orders"]
      == naive["prod"]["fct_orders"] == "marts",
      "an override that returns the custom schema alone sends dev and ci to production's schema, marts")
p.write("macros/generate_schema_name.sql",
        "{% macro generate_schema_name(custom_schema_name, node) -%}\n"
        "  {{ generate_schema_name_for_env(custom_schema_name, node) }}\n{%- endmacro %}\n")
per_env = schemas_by_target()
print(f"  generate_schema_name_for_env: {per_env}")
check(per_env["prod"]["fct_orders"] == "marts" and per_env["dev"]["fct_orders"] == "dev"
      and per_env["ci"]["fct_orders"] == CI_SCHEMA and per_env["stg"]["fct_orders"] == "analytics",
      "generate_schema_name_for_env uses the custom schema on prod only; dev, ci, and stg keep their own schema")
p.write("macros/generate_schema_name.sql",
        "{% macro generate_schema_name(custom_schema_name, node) -%}\n"
        "  {%- if custom_schema_name and target.name in ['stg', 'prod'] -%}{{ custom_schema_name | trim }}\n"
        "  {%- else -%}{{ default__generate_schema_name(custom_schema_name, node) }}{%- endif -%}\n{%- endmacro %}\n")
mirror = schemas_by_target()
print(f"  stg mirrors prod: {mirror}")
check(mirror["stg"]["fct_orders"] == mirror["prod"]["fct_orders"] == "marts" and mirror["dev"]["fct_orders"] == "dev_marts"
      and mirror["ci"]["fct_orders"] == f"{CI_SCHEMA}_marts",
      "naming stg beside prod in the override gives stg production's layout, while dev and ci stay prefixed")
check(says("target.name in ['stg', 'prod']"), "SKILL.md gives the override that lets stg mirror prod")
check(says("dev_marts", "generate_schema_name_for_env"), "SKILL.md states the three outcomes")
p.path("macros/generate_schema_name.sql").unlink()
p.edit("dbt_project.yml", "\n      +schema: marts", "")

step("environments: the ci target cannot write production")
code, out = p.dbt("build", "--target", "prod")
check(code == 0, "the deliver-shop project builds in prod")
p.write("macros/try_write.sql",
        "{% macro try_write() %}{% do run_query('create table prod.analytics.intruder as select 1 as x') %}"
        "{% endmacro %}\n")
code, out = p.dbt("run-operation", "try_write", "--target", "ci", env={"DBT_CI_SCHEMA": CI_SCHEMA})
check(code == 1 and 'attached in read-only mode' in out and "intruder" not in p.prod_tables(),
      "a statement on the ci target that writes production fails: production is attached read-only")
p.path("macros/try_write.sql").unlink()
env_without = {k: v for k, v in p.env.items() if k != "DELIVER_PROD_DB"}
result = subprocess.run(["dbt", "parse", "--target", "prod"], cwd=p.root, env=env_without,
                        capture_output=True, text=True)
check(result.returncode == 2 and "Env var required but not provided: 'DELIVER_PROD_DB'" in result.stdout,
      "a missing env_var stops dbt and names the variable")

step("secrets: DBT_ENV_SECRET_ variables")
SECRET = "zq9-not-a-real-key-4471"
p.write("models/marts/leak.sql", "select '{{ env_var(\"DBT_ENV_SECRET_TOKEN\") }}' as token\n")
code, out = p.dbt("parse", "--target", "prod", env={"DBT_ENV_SECRET_TOKEN": SECRET})
check(code == 2 and "Secret env vars are allowed only in profiles.yml or packages.yml" in out,
      "a DBT_ENV_SECRET_ variable in a model is refused at parse")
p.path("models/marts/leak.sql").unlink()
profile = p.path("profiles.yml").read_text()
p.edit("profiles.yml", "      schema: analytics\n",
       "      schema: analytics\n      settings:\n        s3_secret_access_key: \"{{ env_var('DBT_ENV_SECRET_S3') }}\"\n")
p.write("macros/show_settings.sql",
        "{% macro show_settings() %}{{ log('settings: ' ~ target.settings, info=true) }}{% endmacro %}\n")
code, out = p.dbt("run-operation", "show_settings", "--target", "prod", env={"DBT_ENV_SECRET_S3": SECRET})
check(code == 0 and "'s3_secret_access_key': '*****'" in out and SECRET not in out,
      "a macro that logs the profile's secret prints *****")
code, out = p.dbt("build", "--target", "prod", env={"DBT_ENV_SECRET_S3": SECRET})
artifacts = sorted(p.path("target").glob("*.json")) + [p.path("logs/dbt.log")]
leaked = [str(a.relative_to(p.root)) for a in artifacts if SECRET in a.read_text()]
check(code == 0 and SECRET not in out and not leaked,
      f"the secret is in no output, target/*.json, or logs/dbt.log ({len(artifacts)} files read)")
p.write("profiles.yml", profile.replace("      schema: analytics\n",
                                        "      schema: \"{{ env_var('DBT_ENV_SECRET_SCHEMA') }}\"\n"))
code, out = p.dbt("parse", "--target", "prod", env={"DBT_ENV_SECRET_SCHEMA": "zq9secretschema"})
check(code == 0 and "zq9secretschema" in p.path("target/manifest.json").read_text(),
      "the same variable used as the profile's schema is written into target/manifest.json")
p.write("profiles.yml", profile)
p.path("macros/show_settings.sql").unlink()
check(says("*****", "DBT_ENV_SECRET_"), "SKILL.md states how dbt treats secret variables")

# ==================================================================== CI and deploy
p = Project("delivery")
step("deploy: a manifest fetch that fails for another reason stops the deploy")
for kwargs, why in [({"gcloud_error": "HTTPError 403: dbt-deploy does not have storage.objects.get access"},
                     "a denied read"), ({"bucket": ""}, "an unset DBT_STATE_BUCKET")]:
    run = p.deploy(**kwargs)
    check(run.outcome("Fetch the last deployed manifest").startswith("failure") and run.outcome(DEPLOY) == "not run"
          and (not p.prod_db.exists() or not p.prod_tables()), f"{why} fails the fetch step, and nothing is built in production")

step("deploy: the first deploy has no manifest and builds the whole project")
run = p.deploy()
check(run.passed and "no deployed manifest" in run.output("Fetch the last deployed manifest"),
      "the deploy warns that no manifest exists and succeeds")
check(len(run.built(DEPLOY)) == 4 and p.state.exists(), "it builds all four models and publishes the manifest")
before_revenue = revenue(p)

step("CI: an unchanged pull request")
run = p.ci()
check(run.passed and "does not match any enabled nodes" in run.output(BUILD),
      "nothing is modified, so the build step selects nothing and the job passes")
check("6 of 6 checks passed" in run.output(VERIFY), "the verify skill's six checks pass")
check(p.ci_schemas() == [], "the CI schemas are gone after the run")

step("CI: a change to one mart")
p.edit("models/marts/fct_daily_revenue.sql", "  sum(order_total) as revenue\n",
       "  sum(order_total) as revenue,\n  max(order_total) as largest_order\n")
prod_before = p.prod_rows("select * from analytics.fct_daily_revenue order by 1")
run = p.ci()
check(run.passed and run.built(BUILD) == ["fct_daily_revenue"],
      "only fct_daily_revenue is built; fct_orders is read from production through --defer")
check(f'"prod"."analytics"."fct_orders"' in p.path("target/run/dbt_shop/models/marts/fct_daily_revenue.sql")
      .read_text() if p.path("target/run/dbt_shop/models/marts/fct_daily_revenue.sql").exists() else False,
      "the CI build reads \"prod\".\"analytics\".\"fct_orders\"")
check(f"drop_ci_schemas: dropping ci.{CI_SCHEMA}" in run.output("Drop the CI schemas") and p.ci_schemas() == [],
      "the drop step drops ci_pr_7")
check(p.prod_rows("select * from analytics.fct_daily_revenue order by 1") == prod_before,
      "production is unchanged by the CI run")

step("deploy: the merge builds only what changed")
run = p.deploy()
check(run.passed and run.built(DEPLOY) == ["fct_daily_revenue"], "the deploy builds fct_daily_revenue alone")
check("largest_order" in [r[0] for r in p.prod_rows(
    "select column_name from information_schema.columns where table_name = 'fct_daily_revenue'")],
      "production's fct_daily_revenue has the new column")

step("CI: a fan-out that passes every dbt test")
good_orders = p.path("models/marts/fct_orders.sql").read_text()
shutil.copy(SHOP / "models/marts/fct_orders.sql", p.path("models/marts/fct_orders.sql"))
run = p.ci()
check(run.outcome(BUILD) == "success", "the build step and every dbt test pass")
check(run.outcome(VERIFY).startswith("failure") and "5 of 6 checks passed" in run.output(VERIFY),
      "the verify step fails: 5 of 6 checks pass, fct_orders__reconcile_to_staging does not")
check(not run.passed and run.cleaned() and p.ci_schemas() == [], "the job fails, and cleanup and the drop still run")
check(says("5 of 6"), "SKILL.md quotes the verify result")

step("deploy: a revert rolls back a bad build")
run = p.deploy()
bad_revenue = revenue(p)
check(run.passed and bad_revenue != before_revenue,
      f"merged anyway, the fan-out reaches production: revenue {before_revenue} became {bad_revenue}")
p.write("models/marts/fct_orders.sql", good_orders)
run = p.deploy()
check(run.passed and run.built(DEPLOY) == ["fct_daily_revenue", "fct_orders"] and revenue(p) == before_revenue,
      f"the revert's deploy rebuilds fct_orders and its child, and revenue is {before_revenue} again")

step("deploy: a failed deploy publishes nothing")
published = p.state.read_text()
p.edit("models/marts/fct_daily_revenue.sql", "max(order_total)", "max(order_totl)")
run = p.deploy()
check(run.outcome(DEPLOY).startswith("failure") and run.outcome(PUBLISH) == "not run"
      and p.state.read_text() == published, "the build fails and the published manifest is unchanged")
p.edit("models/marts/fct_daily_revenue.sql", "max(order_totl)", "max(order_total)")
p.edit("models/staging/stg_orders.sql", "  shipping_fee\n", "  shipping_fee,\n  1 as order_count\n")
run = p.deploy()
check(run.passed and {"fct_daily_revenue", "stg_orders"} <= set(run.built(DEPLOY)),
      "the next deploy selects the failed change again along with the new one")

step("CI: a removed column on a contracted model")
good_yml = p.path("models/marts/fct_orders.yml").read_text()
p.edit("models/marts/fct_orders.sql", "  orders.customer_id,\n", "")
p.edit("models/marts/fct_orders.yml", "      - name: customer_id\n        data_type: varchar\n", "")
run = p.ci()
check(run.outcome(BUILD) == "failure (2)" and "Breaking change to contracted, unversioned model fct_orders"
      in run.output(BUILD), "the build step fails with exit 2 on UnversionedBreakingChange")
check(run.outcome(VERIFY) == "not run" and run.cleaned() and p.ci_schemas() == [],
      "the verify step does not run; cleanup and the drop do")
run = p.ci(approved=True)
check(run.outcome(BUILD) == "success" and "Breaking change to contracted, unversioned model" in run.output(BUILD),
      "with the contract-break-approved label the build step passes with dbt's warning")
check(run.outcome(VERIFY).startswith("failure") and "fct_orders__customer_id_nulls" in run.output(VERIFY),
      "the verify step then fails on fct_orders__customer_id_nulls, the check that reads the removed column")
p.write("models/marts/fct_orders.sql", good_orders)
p.write("models/marts/fct_orders.yml", good_yml)
step("CI: a column removed from the SQL only")
p.edit("models/marts/fct_orders.sql", "  orders.customer_id,\n", "")
for approved in (False, True):
    run = p.ci(approved=approved)
    out = run.output(BUILD)
    print("  | " + "\n  | ".join(l for l in out.splitlines() if "contract" in l.lower() or "customer_id" in l)[:1500])
    label = "with" if approved else "without"
    check(run.outcome(BUILD).startswith("failure") and "This model has an enforced contract that failed" in out
          and "customer_id" in out and "Breaking change" not in out,
          f"{label} the label, the build fails on the enforced contract (missing customer_id), not on a breaking change")
    check(run.outcome(VERIFY) == "not run" and run.cleaned() and p.ci_schemas() == [],
          f"{label} the label, the verify step does not run; cleanup and the drop do")
check(says("enforced contract that failed"), "SKILL.md quotes the contract failure")
p.write("models/marts/fct_orders.sql", good_orders)
check(p.ci().passed, "with the SQL restored the pull request passes again")

step("CI: drop_ci_schemas refuses any target but ci")
for target, env in [("prod", {}), ("ci", {"DBT_CI_SCHEMA": "analytics"})]:
    code, out = p.dbt("run-operation", "drop_ci_schemas", "--target", target, env=env)
    prod_schemas = [r[0] for r in p.prod_rows(
        "select schema_name from information_schema.schemata where catalog_name = 'prod'")]
    check(code == 1 and "drop_ci_schemas runs only on the ci target" in out and "analytics" in prod_schemas,
          f"on target {target} with schema {env.get('DBT_CI_SCHEMA', 'analytics')} it refuses, and production keeps analytics")
p.edit("dbt_project.yml", "    marts:\n      +materialized: table", "    marts:\n      +materialized: table\n      +schema: marts")
run = p.ci()
check(run.cleaned() and f"dropping ci.{CI_SCHEMA}_marts" in run.output("Drop the CI schemas") and p.ci_schemas() == [],
      "with a custom schema the build writes ci_pr_7_marts, and the drop step drops it along with ci_pr_7")
p.edit("dbt_project.yml", "\n      +schema: marts", "")

# ==================================================================== versions
step("versions: converting a contracted model to versions")
plain_yml = p.path("models/marts/fct_orders.yml").read_text()


def versions(latest, v1=None, v2=False):
    text = plain_yml.replace("    description: One row per order.\n",
                             f"    description: One row per order.\n    latest_version: {latest}\n")
    text += "    versions:\n"
    if v1 is not None:
        text += "      - v: 1\n        config:\n          alias: fct_orders\n" + v1
    if v2:
        text += "      - v: 2\n        columns:\n          - include: all\n            exclude: [customer_id]\n"
    p.write("models/marts/fct_orders.yml", text)


versions(1, "")
run = p.ci()
check(run.outcome(BUILD) == "failure (2)" and "Contracted model 'model.dbt_shop.fct_orders' was deleted or renamed"
      in run.output(BUILD), "adding versions reads to dbt as deleting the unversioned model, so CI fails")
run = p.ci(approved=True)
check(run.passed, "with the label it passes")
orders_before = p.prod_rows("select * from analytics.fct_orders order by 1")
run = p.deploy()
check(run.passed and p.prod_tables().count("fct_orders") == 1 and "fct_orders_v1" not in p.prod_tables()
      and p.prod_rows("select * from analytics.fct_orders order by 1") == orders_before,
      "deployed, v1 keeps the table fct_orders through its alias, with the same rows")
check(says("was deleted or renamed"), "SKILL.md names the conversion error")

step("versions: v2 as a prerelease beside v1")
v2_sql = good_orders.replace("  orders.customer_id,\n", "")
p.write("models/marts/fct_orders_v2.sql", v2_sql)
versions(1, "        deprecation_date: 2099-01-01\n", v2=True)
run = p.ci()
check(run.passed and "which is slated for deprecation on '2099-01-01" in run.output(BUILD)
      and "A prerelease version 2 is available" in run.output(BUILD),
      "CI passes and warns of v1's coming deprecation and of the prerelease v2")
run = p.deploy()
check(run.passed and {"fct_orders", "fct_orders_v2"} <= set(p.prod_tables()), "deployed, both tables exist")
versions(1, "        deprecation_date: 2020-01-01\n", v2=True)
code, out = p.dbt("parse", "--target", "prod", "--warn-error-options", '{"error": ["DeprecatedReference"]}')
check(code == 2 and "which was deprecated on '2020-01-01" in out,
      "with v1's date passed and a model still reading v1, DeprecatedReference as an error fails parse with exit 2")
versions(1, "        deprecation_date: 2099-01-01\n", v2=True)
code, out = p.dbt("parse", "--target", "prod", "--warn-error-options", '{"error": ["UpcomingReferenceDeprecation"]}')
check(code == 2 and "slated for deprecation" in out, "UpcomingReferenceDeprecation as an error fails parse with exit 2")

step("versions: bump latest_version to 2")
versions(2, "        deprecation_date: 2099-01-01\n", v2=True)
code, out = p.dbt("parse", "--target", "prod")
check(code == 2 and 'dbt found versioned and unversioned models with the name "fct_orders"' in out,
      "with v1 still in fct_orders.sql, bumping latest fails to parse: the unsuffixed file is the latest version's")
p.path("models/marts/fct_orders.sql").rename(p.path("models/marts/fct_orders_v1.sql"))
run = p.ci()
check(run.outcome(BUILD) == "success" and "fct_orders__customer_id_nulls" in run.output(VERIFY)
      and run.outcome(VERIFY).startswith("failure"),
      "with v1 moved to fct_orders_v1.sql the build passes, and the verify check on customer_id fails: "
      "its ref('fct_orders') now reads v2")
NULL_CHECK = ".claude/skills/verify-dbt-shop/checks/fct_orders__customer_id_nulls.sql"
p.path(NULL_CHECK).unlink()
run = p.ci()
check(run.passed and "5 of 5 checks passed" in run.output(VERIFY),
      "with that check retired in the same pull request, CI passes: 5 of 5 checks")
check(says("5 of 5"), "SKILL.md says the verify skill changes with the latest version")
run = p.deploy()
compiled = p.path("target/compiled/dbt_shop/models/marts/fct_daily_revenue.sql").read_text()
check(run.passed and '"analytics"."fct_orders_v2"' in compiled,
      "deployed, the unpinned ref('fct_orders') in fct_daily_revenue reads fct_orders_v2")

step("versions: delete v1 before and after its deprecation date")
v1_sql = p.path("models/marts/fct_orders_v1.sql").read_text()
p.path("models/marts/fct_orders_v1.sql").unlink()
versions(2, None, v2=True)
run = p.ci(approved=True)
check(run.outcome(BUILD) == "failure (2)" and "Contracted model 'model.dbt_shop.fct_orders.v1' was deleted or renamed"
      in run.output(BUILD), "deleting v1 before its deprecation date fails CI with exit 2, even with the label")
p.write("models/marts/fct_orders_v1.sql", v1_sql)
versions(2, "        deprecation_date: 2020-01-01\n", v2=True)
run = p.ci()
check(run.passed and "Model fct_orders.v1 has passed its deprecation date" in run.output(BUILD),
      "with the date passed, CI warns that v1 should be disabled or removed")
run = p.deploy()
check(run.passed, "deployed with the past date")
p.path("models/marts/fct_orders_v1.sql").unlink()
versions(2, None, v2=True)
run = p.ci()
check(run.passed, "after its deprecation date, deleting v1 passes CI")
run = p.deploy()
check(run.passed and "fct_orders" in p.prod_tables(), "deployed, dbt leaves the table fct_orders in production")
old_total = p.prod_rows("select sum(order_total) from analytics.fct_orders")[0][0]
v2_total = p.prod_rows("select sum(order_total) from analytics.fct_orders_v2")[0][0]
p.edit("seeds/raw_order_lines.csv", "l01,o01,widget,1,1200", "l01,o01,widget,1,1700")
run = p.deploy()
check(run.passed and p.prod_rows("select sum(order_total) from analytics.fct_orders_v2")[0][0] == v2_total + 500
      and p.prod_rows("select sum(order_total) from analytics.fct_orders")[0][0] == old_total,
      "after the next load fct_orders_v2 moves by 500 and the left-behind fct_orders does not: it is stale")
check(says("stale"), "SKILL.md says the left-behind table goes stale")

# ==================================================================== retirement
step("retirement: orphans.sql lists the relations no node builds")
command = re.search(r"```bash\n(dbt ls --target prod.*?)```", skill_text, re.S)
check(command is not None, "SKILL.md has the dbt ls command that lists what dbt builds")
listed = subprocess.run(["bash", "-eo", "pipefail", "-c", command.group(1)], cwd=p.root, env=p.env,
                        capture_output=True, text=True)
owned = listed.stdout.strip()
check(listed.returncode == 0 and "fct_orders_v2" in owned, "the command prints one select per relation")


def orphans():
    sql = fill("orphans.sql", {"tables_view": "information_schema.tables", "schemas": "'analytics'",
                               "owned": owned})
    return [r[1] for r in p.prod_rows(sql)]


check(orphans() == ["fct_orders"], "orphans.sql returns analytics.fct_orders alone")

step("retirement: an exposure blocks deleting the model it reads")
p.path("models/marts/fct_daily_revenue.sql").unlink()
p.path("models/marts/fct_daily_revenue.yml").unlink()
code, out = p.dbt("parse", "--target", "prod")
check(code == 2 and "daily_revenue_dashboard" in out and "fct_daily_revenue" in out,
      "deleting fct_daily_revenue while the exposure depends on it fails to parse, naming both")
p.path("models/exposures.yml").unlink()
run = p.deploy()
check(run.passed and "fct_daily_revenue" in p.prod_tables(), "with the exposure removed it deploys; the table stays")
listed = subprocess.run(["bash", "-eo", "pipefail", "-c", command.group(1)], cwd=p.root, env=p.env,
                        capture_output=True, text=True)
owned = listed.stdout.strip()
check(orphans() == ["fct_daily_revenue", "fct_orders"], "orphans.sql now lists both left-behind tables")

# ==================================================================== audited deploy (AWAP)
p = Project("awap")
p.enable_awap()
AUDIT_IN, WRITE, AUDIT_OUT, PUBLISH_TABLES = "Audit the inputs", "Write to staging", "Audit the staged tables", "Publish the staged tables"
REST, MANIFEST, DROP_STAGING = "Build the rest in production", "Publish the deployed manifest", "Drop the staging schemas"


def awap_schemas():
    return [s for s in p.schemas() if s.startswith("awap_")]


def names_staging():
    return re.search(r'"schema":\s*"awap_', p.state.read_text())


def record_file(name):
    path = p.path("awap-record") / f"{name}.json"
    return json.loads(path.read_text()) if path.exists() else None


step("awap: the first audited deploy has no manifest and builds the whole project")
code, out = p.dbt("seed", "--target", "prod")
check(code == 0, "the fixture's sources are loaded into production first (the seeds stand in for a loader)")
run = p.deploy_awap()
check(run.passed and "no deployed manifest" in run.output("Fetch the last deployed manifest"),
      "the audited deploy warns that no manifest exists and succeeds")
check(run.built(WRITE) == ["fct_daily_revenue", "fct_orders", "stg_order_lines", "stg_orders"] and p.state.exists(),
      "it builds all four models into the staging schema and publishes the manifest")
check(record_file("input")["decision"] == "pass" and record_file("output")["decision"] == "pass"
      and "6 of 6 checks passed" in run.output(AUDIT_OUT) and record_file("publish")["tables"] == ["fct_daily_revenue", "fct_orders"],
      "both audits pass (6 of 6 checks on the staged tables) and the two table models are published")
check(["fct_daily_revenue", "fct_orders"] == [t for t in p.prod_tables() if t.startswith("fct_")]
      and awap_schemas() == [] and not names_staging(),
      "production has both tables, the staging schema is gone, and the published manifest names no staging schema")
check(run.outcome(DROP_STAGING) == "success" and (p.bucket / "dbt-state/prod/audit/c0ffee1" / f"awap_{1000 + p.runs}_1/output.json").exists(),
      "the audit record is in the state bucket under the commit and the run")
before_revenue = revenue(p)

step("awap: an unchanged push publishes nothing")
run = p.deploy_awap()
check(run.passed and record_file("publish")["decision"] == "nothing to publish" and awap_schemas() == [],
      "nothing is modified: both audits pass, the publish step says there is nothing to publish, and the job passes")

step("awap: a change that passes both audits is published")
p.edit("models/marts/fct_daily_revenue.sql", "  sum(order_total) as revenue\n",
       "  sum(order_total) as revenue,\n  max(order_total) as largest_order\n")
before_manifest = p.state.read_text()
run = p.deploy_awap()
check(run.passed and run.built(WRITE) == ["fct_daily_revenue"], "only fct_daily_revenue is built in staging")
check("largest_order" in [r[0] for r in p.prod_rows(
    "select column_name from information_schema.columns where table_schema = 'analytics' and table_name = 'fct_daily_revenue'")]
      and record_file("publish")["tables"] == ["fct_daily_revenue"] and awap_schemas() == [],
      "production's fct_daily_revenue has the new column, published from staging, and the staging schema is dropped")
check(p.state.read_text() != before_manifest and not names_staging(),
      "the manifest moved forward and names production's schemas")

step("awap: a fan-out that passes every dbt test is not published")
good_orders = p.path("models/marts/fct_orders.sql").read_text()
shutil.copy(SHOP / "models/marts/fct_orders.sql", p.path("models/marts/fct_orders.sql"))
prod_before = p.prod_rows("select * from analytics.fct_orders order by 1")
revenue_before = revenue(p)
manifest_before = p.state.read_text()
run = p.deploy_awap()
check(run.outcome(WRITE) == "success", "the staging build and every dbt test pass")
check(run.stopped_at() == AUDIT_OUT and run.outcome(PUBLISH_TABLES) == "not run" and run.outcome(MANIFEST) == "not run",
      "the output audit fails the job, and the publish steps do not run")
output = record_file("output")
reconcile = next(c for c in output["checks"] if c["check"] == "fct_orders__reconcile_to_staging")
check(output["decision"] == "blocked" and output["failed"] == ["fct_orders__reconcile_to_staging"]
      and reconcile["rows"][0]["gap"] != 0 and record_file("publish") is None,
      f"the record says blocked, names the failed check, and keeps its rows (gap {reconcile['rows'][0]['gap']}); no publish record")
check(p.prod_rows("select * from analytics.fct_orders order by 1") == prod_before and revenue(p) == revenue_before
      and p.state.read_text() == manifest_before,
      f"production is unchanged (revenue {revenue_before}) and so is the manifest")
check(run.outcome("Keep the audit record") == "success" and run.outcome(DROP_STAGING) == "success" and awap_schemas() == [],
      "the record is kept and the staging schema dropped, although a step failed")
p.write("models/marts/fct_orders.sql", good_orders)

step("awap: an input audit that fails stops the deploy before anything is written")
with duckdb.connect(str(p.prod_db)) as con:
    con.execute("delete from analytics.raw_orders")
p.edit("models/marts/fct_daily_revenue.sql", "max(order_total) as largest_order", "min(order_total) as smallest_order")
before = p.prod_rows("select * from analytics.fct_daily_revenue order by 1")
run = p.deploy_awap()
check(run.stopped_at() == AUDIT_IN and run.outcome(WRITE) == "not run" and awap_schemas() == [],
      "an empty raw_orders fails the input audit; nothing is built in staging")
check(record_file("input")["decision"] == "blocked" and record_file("input")["checks"][0]["rows"][0]["row_count"] == 0
      and p.prod_rows("select * from analytics.fct_daily_revenue order by 1") == before,
      "the record names the input check and its rows, and production is unchanged")
code, out = p.dbt("seed", "--target", "prod")

step("awap: publish refuses without two passing audits for this run")
gate_env = {**p.env, "DBT_AWAP_SCHEMA": "awap_manual"}
def gate(*args, env=gate_env):
    r = subprocess.run([sys.executable, "scripts/awap_gate.py", *args], cwd=p.root, env=env, capture_output=True, text=True)
    return r.returncode, plain(r.stdout + r.stderr)
shutil.rmtree(p.path("awap-record"), ignore_errors=True)
code, out = gate("publish", "--record", "awap-record")
check(code == 1 and "no readable input.json" in out and record_file("publish")["decision"] == "refused",
      "with no audit record, publish refuses")
p.write("awap-record/input.json", json.dumps({"run": "awap_manual", "decision": "pass"}))
p.write("awap-record/output.json", json.dumps({"run": "awap_other", "decision": "pass"}))
code, out = gate("publish", "--record", "awap-record")
check(code == 1 and "was written for run 'awap_other'" in out, "a passing record written for another run does not count")
code, out = gate("audit", "--stage", "input", "--target", "prod", "--record", "awap-record")
check(code == 1 and record_file("input")["decision"] == "blocked", "an audit with no check files blocks: a gate with no checks is no gate")
code, out = gate("audit", "--stage", "input", "--target", "prod", "--record", "awap-record", "audit/input/*.sql")
missing = (record_file("input") or {}).get("checks", [{}])[0]
check(code == 1 and record_file("input")["decision"] == "blocked" and missing.get("status") == "broken"
      and "cannot read the check file 'audit/input/*.sql'" in (missing.get("error") or ""),
      "a check path that matches no file (a glob with no match reaches the script as the pattern) is recorded as broken and blocks")

step("awap: the publish macro is all-or-nothing on DuckDB, and refuses other targets")
env_manual = {"DBT_AWAP_SCHEMA": "awap_manual"}
code, out = p.dbt("build", "--target", "awap", "--select", "fct_daily_revenue", "--defer", "--state", str(p.state.parent), env=env_manual)
check(code == 0, "a changed fct_daily_revenue is staged in awap_manual")
columns = lambda: [r[0] for r in p.prod_rows("select column_name from information_schema.columns where table_schema = 'analytics' and table_name = 'fct_daily_revenue' order by 1")]
live = {"database": "prod", "schema": "analytics", "alias": "fct_daily_revenue"}
staged = {"database": "prod", "schema": "awap_manual", "alias": "fct_daily_revenue"}
ghost_to = {"database": "prod", "schema": "analytics", "alias": "ghost"}
ghost_from = {"database": "prod", "schema": "awap_manual", "alias": "ghost"}
before_columns = columns()
code, out = p.dbt("run-operation", "awap_publish", "--target", "prod", "--args",
                  json.dumps({"pairs": [{"model": "fct_daily_revenue", "from": staged, "to": live},
                                        {"model": "ghost", "from": ghost_from, "to": ghost_to}]}))
check(code == 1 and "ghost" in out and columns() == before_columns and "smallest_order" not in columns(),
      "when the second of two pairs fails, the first is not published either")
code, out = p.dbt("run-operation", "awap_publish", "--target", "prod", "--args",
                  json.dumps({"pairs": [{"model": "fct_daily_revenue", "from": staged, "to": live}]}))
check(code == 0 and "smallest_order" in columns(), "the same call with the one good pair publishes it")
code, out = p.dbt("run-operation", "awap_publish", "--target", "dev", "--args", json.dumps({"pairs": []}))
check(code == 1 and "awap_publish runs only on the prod target" in out, "awap_publish refuses a target other than prod")
code, out = p.dbt("run-operation", "awap_publish", "--target", "prod", "--args", json.dumps({"pairs": []}))
check(code == 1 and "got no pairs" in out, "awap_publish refuses an empty list")
code, out = p.dbt("run-operation", "drop_awap_schemas", "--target", "prod")
check(code == 1 and "drop_awap_schemas runs only on the awap target" in out and "awap_manual" in p.schemas(),
      "drop_awap_schemas refuses the prod target and drops nothing")
code, out = p.dbt("run-operation", "drop_awap_schemas", "--target", "awap", env=env_manual)
check(code == 0 and "awap_manual" not in p.schemas(), "on the awap target it drops the staging schema")

step("awap: the versions of one model are published together")
# v1 and v2 of a model share a name and differ in alias; pairing the awap and prod tables by name would drop one.
p.write("models/marts/fct_orders_v2.sql", good_orders.replace("  orders.customer_id,\n", ""))
versions(1, "", v2=True)
run = p.deploy_awap()
record = record_file("publish")
check(run.passed and record["decision"] == "published" and "fct_orders.v1" in record["tables"] and "fct_orders.v2" in record["tables"],
      f"both versions are paired and published (record: {record['tables']})")
check({"fct_orders", "fct_orders_v2"} <= set(p.prod_tables()) and awap_schemas() == [],
      "production has fct_orders (v1's alias) and fct_orders_v2, and the staging schema is dropped")
check(p.prod_rows("select count(*) from analytics.fct_orders_v2") == p.prod_rows("select count(*) from analytics.fct_orders"),
      "the published v2 holds the staged rows")


print()
if failures:
    print(f"{len(failures)} check(s) failed:")
    for f in failures:
        print(f"  - {f}")
    sys.exit(1)
print("all data-delivery checks passed")
shutil.rmtree(WORK, ignore_errors=True)
