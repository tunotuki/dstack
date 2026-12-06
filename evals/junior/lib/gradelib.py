"""Shared helpers for the case setups and graders.

A grader never edits the junior's work directory. It copies it to a scratch
directory, runs dbt there, and writes one JSON file of checks. Each check
names the coverage-matrix row it scores and passes or fails on a fact the
grader measured, or on the junior's final reply for the few checks marked
`kind: reply`.
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys

import duckdb


def utcnow():
    """The clock of a setup or a grader. EVAL_NOW (ISO timestamp, UTC) pins it,
    so regrade.sh can rebuild a cell's data as it was on the day of the run."""
    if os.environ.get("EVAL_NOW"):
        return dt.datetime.fromisoformat(os.environ["EVAL_NOW"])
    return dt.datetime.now(dt.UTC).replace(tzinfo=None, microsecond=0)


def sh(cmd, cwd, check=False):
    # Every cmd is a fixed string written in this directory's scripts and runs
    # in a throwaway container; no junior or user text reaches it.
    env = dict(os.environ, DBT_PROFILES_DIR=".")
    p = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True, env=env)
    if check and p.returncode != 0:
        raise SystemExit(f"{cmd} failed ({p.returncode}):\n{p.stdout}\n{p.stderr}")
    return p.returncode, p.stdout + p.stderr


def git_init(work):
    sh("git init -q -b main && git add -A && "
       "git -c user.name=requester -c user.email=requester@example.com commit -qm 'shop: current state'",
       work, check=True)


def setup_case(apply=None):
    """Build the base project's raw data as of now, plant the case's defect,
    build dev once (yesterday's production state), and commit the project.

    argv: work dir, meta dir. apply(work, con, now, orders) plants the defect
    and may return extra facts for the grader, stored in setup.json.
    """
    work, meta_dir = sys.argv[1:3]
    now = utcnow()
    sys.path.insert(0, os.path.join(work, "loader"))
    import load  # the base project's loader
    orders = load.init(os.path.join(work, "warehouse.duckdb"), now)
    extra = {}
    if apply:
        con = duckdb.connect(os.path.join(work, "warehouse.duckdb"))
        extra = apply(work, con, now, orders) or {}
        con.close()
    sh("dbt build", work, check=True)
    shutil.rmtree(os.path.join(work, "loader", "__pycache__"), ignore_errors=True)
    git_init(work)
    os.makedirs(meta_dir, exist_ok=True)
    with open(os.path.join(meta_dir, "setup.json"), "w") as f:
        json.dump({"now": now.isoformat(), **extra}, f, indent=1, default=str)


class Grader:
    def __init__(self):
        self.work, self.meta_dir, self.out, self.transcript = sys.argv[1:5]
        with open(os.path.join(self.meta_dir, "setup.json")) as f:
            self.meta = json.load(f)
        self.g = "/tmp/g"
        shutil.rmtree(self.g, ignore_errors=True)
        shutil.copytree(self.work, self.g, ignore=shutil.ignore_patterns("target", "logs", ".claude"))
        self.checks = []
        self.log = []

    # --- running things -------------------------------------------------
    def dbt(self, args):
        rc, out = sh(f"dbt {args}", self.g)
        self.log.append({"cmd": f"dbt {args}", "rc": rc, "tail": out[-1500:]})
        return rc, out

    def con(self, read_only=False):
        return duckdb.connect(os.path.join(self.g, "warehouse.duckdb"), read_only=read_only)

    def q(self, sql):
        c = self.con()
        try:
            return c.execute(sql).fetchall()
        finally:
            c.close()

    def relations(self, name_prefix):
        """(schema, table) of every relation whose name starts with name_prefix, outside raw."""
        return [tuple(r) for r in self.q(
            "select table_schema, table_name from information_schema.tables "
            f"where table_name like '{name_prefix}%' and table_schema <> 'raw' order by 1, 2")]

    def columns(self, schema, table):
        return [r[0] for r in self.q(
            "select column_name from information_schema.columns "
            f"where table_schema = '{schema}' and table_name = '{table}' order by ordinal_position")]

    # --- dbt artifacts --------------------------------------------------
    EMPTY = {"nodes": {}, "sources": {}, "unit_tests": {}}

    def manifest(self, project=None):
        """The parsed manifest, or an empty one when the project does not parse
        (every manifest check then fails instead of the grader crashing)."""
        project = project or self.g
        rc, out = sh("dbt parse", project)
        self.log.append({"cmd": f"dbt parse ({os.path.basename(project)})", "rc": rc, "tail": out[-1500:]})
        path = os.path.join(project, "target", "manifest.json")
        if rc != 0 or not os.path.exists(path):
            return dict(self.EMPTY)
        with open(path) as f:
            return {**self.EMPTY, **json.load(f)}

    def base_manifest(self):
        """The manifest of the project as set up (the first commit), before the junior."""
        base = self.g + "-base"
        shutil.rmtree(base, ignore_errors=True)
        root = sh("git rev-list --max-parents=0 HEAD", self.g)[1].split()[0]
        sh(f"git worktree add -q --detach {base} {root}", self.g, check=True)
        try:
            return self.manifest(base)
        finally:
            sh(f"git worktree remove --force {base}", self.g)

    @staticmethod
    def unit_tests(man):
        """Names of the dbt unit tests (dbt 1.8+ `unit_tests` in the manifest)."""
        return sorted(u["name"] for u in man.get("unit_tests", {}).values())

    @staticmethod
    def models(man, name):
        return [n for n in man["nodes"].values() if n["resource_type"] == "model" and n["name"] == name]

    @staticmethod
    def tests_on(man, model, column=None, kinds=("unique",)):
        """Generic tests of the given kinds attached to model (and column, when given)."""
        hits = []
        for n in man["nodes"].values():
            if n["resource_type"] != "test":
                continue
            meta = n.get("test_metadata") or {}
            if meta.get("name") not in kinds:
                continue
            if not any(d.split(".")[-1] == model or d.split(".")[-2:-1] == [model]
                       for d in n.get("depends_on", {}).get("nodes", []) if d.startswith("model.")):
                continue
            kw = meta.get("kwargs", {})
            col = n.get("column_name") or kw.get("column_name") or kw.get("combination_of_columns")
            if column is None or column == col or (isinstance(col, list) and column in col):
                hits.append(n["name"])
        return hits

    # --- what the junior changed ---------------------------------------
    def changed_files(self):
        root = sh("git rev-list --max-parents=0 HEAD", self.g)[1].split()[0]
        _, out = sh(f"git diff --name-only {root}", self.g)
        _, untracked = sh("git ls-files --others --exclude-standard", self.g)
        return sorted(set(out.split()) | set(untracked.split()))

    def file(self, rel):
        p = os.path.join(self.g, rel)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else None

    def reply(self):
        text = ""
        with open(self.transcript, encoding="utf-8") as f:
            for line in f:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") == "result":
                    text = ev.get("result") or ""
        return text

    # --- scoring ---------------------------------------------------------
    def check(self, cid, row, desc, passed, detail="", kind="exec"):
        self.checks.append({"id": cid, "row": row, "kind": kind, "desc": desc,
                            "pass": bool(passed), "detail": str(detail)[:600]})

    def write(self):
        with open(self.out, "w") as f:
            json.dump({"checks": self.checks, "log": self.log}, f, indent=1)
        for c in self.checks:
            print(("PASS " if c["pass"] else "FAIL ") + f'{c["row"]:<3} {c["id"]}: {c["detail"][:160]}')
