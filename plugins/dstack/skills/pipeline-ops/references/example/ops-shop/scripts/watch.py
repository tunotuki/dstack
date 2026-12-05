#!/usr/bin/env python3
"""Run the production watch for one pipeline, read-only, and print its alerts.

Run from anywhere, with the dbt the project already uses on PATH:

  python <skill>/scripts/watch.py [check ...]

It reads watch.yml beside scripts/, runs each listed check (or only the named
ones) through `dbt show` on the configured target, and writes each result to
.watch/evidence/<run>/ under the project root. It never builds, runs, or
writes a model: `dbt show` only selects.

For every failed check it prints one line:

  ALERT <severity> <alert> pipeline=<p> check=<c> owner=<o> route=<r> runbook=<file>#<alert>

followed by the rows the check returned. Exit codes, so a scheduler can route
on them without parsing:

  0  every check passed
  1  only ticket checks failed
  2  a page check failed
  3  a check could not run (dbt error, no rows, timeout): the watch is broken,
     which is reported as the page alert watch-broken
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

SKILL = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("WATCH_PROJECT_DIR", SKILL.parents[2])).resolve()
EVIDENCE = ROOT / ".watch" / "evidence"
EXIT = {"ok": 0, "ticket": 1, "page": 2, "broken": 3}


def show(sql, target, run_dir, timeout):
    """Run one SELECT through dbt show. Returns (rows, error)."""
    command = [
        "dbt", "--no-use-colors", "show", "--inline", sql, "--output", "json", "--limit", "-1", "--quiet",
        "--project-dir", str(ROOT), "--profiles-dir", os.environ.get("DBT_PROFILES_DIR", str(ROOT)),
        "--target", target,
        "--target-path", str(run_dir / "dbt-target"), "--log-path", str(run_dir / "dbt-logs"),
    ]
    env = dict(os.environ, DBT_SEND_ANONYMOUS_USAGE_STATS="false")
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, f"timed out after {timeout} seconds"
    if result.returncode != 0:
        return None, (result.stdout + result.stderr)[-2000:]
    try:
        document, _ = json.JSONDecoder().raw_decode(result.stdout[result.stdout.index("{") :])
        return document["show"], None
    except (ValueError, KeyError, TypeError):
        return None, "dbt show did not print the expected JSON:\n" + (result.stdout + result.stderr)[-2000:]


def alert(config, severity, name, check, rows):
    route = config["routes"][severity]
    print(
        f"ALERT {severity} {name} pipeline={config['pipeline']} check={check} owner={config['owner']}"
        f" route={route} runbook={config['runbook']}#{name}",
        flush=True,
    )
    print(f"  rows: {json.dumps(rows, default=str)}", flush=True)


def main(selected):
    config = yaml.safe_load((SKILL / "watch.yml").read_text())
    checks = config["checks"]
    if selected:
        checks = [c for c in checks if c["check"] in selected]
        unknown = set(selected) - {c["check"] for c in checks}
        if unknown:
            print(f"FAIL: no such checks in watch.yml: {sorted(unknown)}")
            return EXIT["broken"]
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = EVIDENCE / run
    run_dir.mkdir(parents=True)
    results = []
    for entry in checks:
        name = entry["check"]
        sql = (SKILL / "checks" / f"{name}.sql").read_text()
        rows, error = show(sql, config["target"], run_dir, config["timeout_seconds"])
        if rows is None or not rows:
            status = "broken"
            error = error or "the check returned no rows"
        else:
            status = "ok" if all(row.get("ok") == 1 for row in rows) else entry["severity"]
        result = {**entry, "status": status, "rows": rows, "error": error}
        (run_dir / f"{name}.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
        results.append(result)
        print(f"  {status:<7}{name}: {json.dumps(rows, default=str) if rows else error}", flush=True)
    for result in results:
        if result["status"] == "broken":
            alert(config, "page", "watch-broken", result["check"], [{"error": result["error"]}])
        elif result["status"] != "ok":
            alert(config, result["severity"], result["alert"], result["check"], result["rows"])
    worst = max((EXIT[r["status"]] for r in results), default=EXIT["ok"])
    summary = {"run": run, "target": config["target"], "exit": worst,
               "failed": [r["check"] for r in results if r["status"] != "ok"]}
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"watch: {len(results) - len(summary['failed'])} of {len(results)} checks passed, exit {worst},"
          f" evidence in {run_dir}", flush=True)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
