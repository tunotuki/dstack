#!/usr/bin/env python3
"""Build dbt-shop into a scratch DuckDB file, check it, and clean up.

Run from anywhere, with the dbt the project already uses on PATH:

  python .claude/skills/verify-dbt-shop/scripts/verify.py launch
  python .claude/skills/verify-dbt-shop/scripts/verify.py doctor
  python .claude/skills/verify-dbt-shop/scripts/verify.py drive [feature ...]
  python .claude/skills/verify-dbt-shop/scripts/verify.py cleanup

launch builds every seed, model, and data test into .verify/scratch/.
drive runs checks/<feature>__<check>.sql through `dbt show` and writes each
result to .verify/evidence/<run>/. cleanup deletes .verify/scratch/ only.
Every command exits 0 on success and 1 on a failed check or a refused step.
"""

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[2]
SCRATCH = ROOT / ".verify" / "scratch"
EVIDENCE = ROOT / ".verify" / "evidence"
DATABASE = SCRATCH / "shop.duckdb"
RUN_FILE = SCRATCH / "run"
MODELS = ["fct_orders", "fct_daily_revenue"]


def fail(message):
    print(f"FAIL: {message}", flush=True)
    sys.exit(1)


def run_dbt(*args):
    env = dict(os.environ, DBT_SHOP_DB=str(DATABASE), DBT_SEND_ANONYMOUS_USAGE_STATS="false")
    command = [
        "dbt", "--no-use-colors", *args,
        "--project-dir", str(ROOT),
        "--profiles-dir", str(ROOT),
        "--target", "dev",
        "--log-path", str(SCRATCH / "logs"),
    ]
    if args[0] != "debug":
        command += ["--target-path", str(SCRATCH / "target")]
    return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)


def dbt(*args):
    result = run_dbt(*args)
    return result.returncode, result.stdout + result.stderr


def show(sql):
    # Parse stdout alone: dbt prints warnings on stderr, and a joined stream is
    # not JSON. Any output that is not the expected document is a failed check
    # (rows None), not a traceback.
    result = run_dbt("show", "--inline", sql, "--output", "json", "--limit", "-1", "--quiet")
    output = result.stdout + result.stderr
    if result.returncode != 0:
        return None, output
    try:
        document, _ = json.JSONDecoder().raw_decode(result.stdout[result.stdout.index("{") :])
        return document["show"], output
    except (ValueError, KeyError, TypeError):
        return None, "dbt show did not print the expected JSON:\n" + output[-2000:]


def run_dir():
    if not RUN_FILE.exists():
        fail(f"no run in progress: {RUN_FILE} is missing. Run launch first.")
    return EVIDENCE / RUN_FILE.read_text().strip()


def check_routing():
    # DuckDB creates a missing database file on connect, so prove the profile
    # routes through DBT_SHOP_DB before dbt opens its first connection.
    if "env_var('DBT_SHOP_DB'" not in (ROOT / "profiles.yml").read_text():
        fail("profiles.yml no longer reads DBT_SHOP_DB, so dbt would open a database outside the scratch file")


def launch():
    check_routing()
    if SCRATCH.exists():
        fail(f"{SCRATCH} exists, so a run is in progress or was not cleaned up. Run cleanup first.")
    SCRATCH.mkdir(parents=True)
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    RUN_FILE.write_text(run + "\n")
    evidence = EVIDENCE / run
    evidence.mkdir(parents=True)
    code, output = dbt("build")
    (evidence / "launch.log").write_text(output)
    if code != 0:
        fail(f"dbt build exited {code}; the log is {evidence / 'launch.log'}")
    print(f"launch: ok, run {run}, database {DATABASE}")


def doctor():
    evidence = run_dir()
    problems = []
    check_routing()
    if not DATABASE.exists():
        problems.append(f"{DATABASE} does not exist")
    code, output = dbt("debug", "--connection")
    if code != 0 or "[OK connection ok]" not in output:
        problems.append("dbt debug --connection did not pass:\n" + output[-2000:])
    if f"path: {DATABASE}\n" not in output:
        problems.append(f"the dev target does not resolve to {DATABASE}, so dbt may build outside the scratch file")
    if problems:
        fail("; ".join(problems))
    rows, output = show("select table_name from information_schema.tables where table_schema = 'dev'")
    present = {row["table_name"] for row in rows or []}
    missing = [model for model in MODELS if model not in present]
    if rows is None or missing:
        problems.append(f"models missing from the scratch database: {missing or output[-2000:]}")
    version = subprocess.run(["dbt", "--version"], capture_output=True, text=True).stdout
    (evidence / "doctor.txt").write_text(version + "\n" + "\n".join(problems or ["ok"]) + "\n")
    if problems:
        fail("; ".join(problems))
    print(f"doctor: ok, {DATABASE} holds {', '.join(MODELS)}")


def drive(features):
    evidence = run_dir()
    checks = sorted((SKILL / "checks").glob("*.sql"))
    if features:
        checks = [c for c in checks if c.stem.split("__")[0] in features]
        unknown = set(features) - {c.stem.split("__")[0] for c in checks}
        if unknown:
            fail(f"no checks for {sorted(unknown)}")
    results = []
    for check in checks:
        sql = check.read_text()
        rows, output = show(sql)
        ok = bool(rows) and all(row.get("ok") == 1 for row in rows)
        result = {"check": check.stem, "ok": ok, "rows": rows, "error": None if rows is not None else output[-2000:]}
        (evidence / f"{check.stem}.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
        results.append(result)
        print(f"  {'ok  ' if ok else 'FAIL'} {check.stem}: {json.dumps(rows, default=str)}", flush=True)
    failed = [r["check"] for r in results if not r["ok"]]
    summary = {"checks": len(results), "failed": failed}
    (evidence / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"drive: {len(results) - len(failed)} of {len(results)} checks passed, evidence in {evidence}")
    if failed:
        fail(f"failed checks: {', '.join(failed)}")


def cleanup():
    run = RUN_FILE.read_text().strip() if RUN_FILE.exists() else None
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    if run:
        kept = EVIDENCE / run
        if not kept.is_dir():
            fail(f"evidence for run {run} is gone from {kept}")
        print(f"cleanup: removed {SCRATCH}, kept {kept}")
    else:
        print(f"cleanup: nothing to remove at {SCRATCH}")


if __name__ == "__main__":
    step, *rest = sys.argv[1:] or ["help"]
    if step == "launch":
        launch()
    elif step == "doctor":
        doctor()
    elif step == "drive":
        drive(rest)
    elif step == "cleanup":
        cleanup()
    else:
        print(__doc__)
        sys.exit(1)
