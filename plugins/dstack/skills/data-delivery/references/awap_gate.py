#!/usr/bin/env python3
"""The gate of data-delivery's audit-write-audit-publish deploy (dbt-deploy-awap.yml).

Two commands. Both write a JSON record into the --record directory, whatever the outcome.

  awap_gate.py audit --stage input|output --target <target> --record <dir> [--state <dir>] <check.sql> ...

    Runs each check through `dbt show --inline` on the target and decides. A check passes when it returns at
    least one row and every row has ok = 1 (the contract of quality-watch's check templates). A check that
    errors, or returns no rows, fails the gate too: a check that cannot run proves nothing. Writes
    <record>/<stage>.json with the decision (pass or blocked) and the rows each check returned. Exit 0 on
    pass, 1 on blocked. It selects only. --state adds `--defer --state <dir>`, so a ref() to a model the
    staging build did not rebuild reads production's table.

  awap_gate.py publish --record <dir> [--select <selector>] [--state <dir>]

    Refuses unless <record>/input.json and <record>/output.json both say pass and were written for this run
    (DBT_AWAP_SCHEMA). Then lists the table models in the selection under the awap target and under prod, pairs
    them by unique_id (the versions of a model share a name), and runs the awap_publish macro (awap_publish.sql) on prod. Writes <record>/publish.json.
    Exit 0 when published or when the selection holds no table model, 1 when refused or failed.

The staging schema is the awap target's schema, from DBT_AWAP_SCHEMA; set it to one value per run.
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def dbt(*args, cwd=None):
    env = dict(os.environ, DBT_SEND_ANONYMOUS_USAGE_STATS="false")
    return subprocess.run(["dbt", "--no-use-colors", *args], cwd=cwd, env=env, capture_output=True, text=True)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write(record, name, document):
    record.mkdir(parents=True, exist_ok=True)
    document = {"run": os.environ.get("DBT_AWAP_SCHEMA", ""), "at": now(), "git_sha": os.environ.get("GITHUB_SHA", ""),
                **document}
    (record / name).write_text(json.dumps(document, indent=2, default=str) + "\n")


def show(sql, target, state, record):
    command = ["show", "--inline", sql, "--output", "json", "--limit", "-1", "--quiet", "--target", target,
               "--target-path", str(record / "dbt-target"), "--log-path", str(record / "dbt-logs")]
    if state:
        command += ["--defer", "--state", state]
    result = dbt(*command)
    if result.returncode != 0:
        return None, (result.stdout + result.stderr)[-2000:]
    try:
        document, _ = json.JSONDecoder().raw_decode(result.stdout[result.stdout.index("{"):])
        return document["show"], None
    except (ValueError, KeyError, TypeError):
        return None, "dbt show did not print the expected JSON:\n" + (result.stdout + result.stderr)[-2000:]


def audit(args):
    record = Path(args.record)
    checks = []
    for path in args.checks:
        try:
            sql = Path(path).read_text()
        except OSError as problem:
            # A glob that matched nothing reaches here as the literal pattern. A check that is not there proves
            # nothing, so it is recorded as broken, like one that errors.
            rows, error = None, f"cannot read the check file {path!r}: {problem.strerror or problem}"
        else:
            rows, error = show(sql, args.target, args.state, record)
        if rows is None or not rows:
            status, error = "broken", error or "the check returned no rows"
        else:
            status = "ok" if all(row.get("ok") == 1 for row in rows) else "failed"
        checks.append({"check": Path(path).stem, "status": status, "rows": rows, "error": error})
        print(f"  {status:<7}{Path(path).stem}: {json.dumps(rows, default=str) if rows else error}", flush=True)
    if not checks:
        # A gate with no checks would pass everything, which is the same as having no gate.
        checks.append({"check": "(none)", "status": "broken", "rows": None, "error": "no check files were given"})
        print("  broken no check files were given", flush=True)
    failed = [c["check"] for c in checks if c["status"] != "ok"]
    decision = "blocked" if failed else "pass"
    write(record, f"{args.stage}.json", {"stage": args.stage, "target": args.target, "decision": decision,
                                         "failed": failed, "checks": checks})
    print(f"awap {args.stage} audit: {decision}, {len(checks) - len(failed)} of {len(checks)} checks passed", flush=True)
    return 0 if decision == "pass" else 1


def relations(target, select, state):
    command = ["ls", "--target", target, "--resource-type", "model", "--select",
               f"{select},config.materialized:table" if select else "config.materialized:table",
               "--output", "json", "--output-keys", "unique_id", "database", "schema", "alias", "--quiet"]
    if state:
        command += ["--state", state]
    result = dbt(*command)
    if result.returncode != 0:
        raise RuntimeError(f"dbt ls --target {target} failed:\n{(result.stdout + result.stderr)[-2000:]}")
    # Keyed by unique_id, not name: the versions of one model (v1, v2) share a name and differ in alias.
    rows = [json.loads(l) for l in result.stdout.splitlines() if l.startswith("{")]
    found = {r["unique_id"]: r for r in rows}
    if len(found) != len(rows):
        raise RuntimeError(f"dbt ls --target {target} listed a model twice; refusing to pair them")
    return found


def publish(args):
    record = Path(args.record)
    run = os.environ.get("DBT_AWAP_SCHEMA", "")
    problems = []
    for stage in ["input", "output"]:
        try:
            document = json.loads((record / f"{stage}.json").read_text())
        except (OSError, ValueError):
            problems.append(f"no readable {stage}.json: the {stage} audit has not run")
            continue
        if document.get("decision") != "pass":
            problems.append(f"the {stage} audit did not pass ({document.get('decision')})")
        if not run or document.get("run") != run:
            problems.append(f"{stage}.json was written for run {document.get('run')!r}, not {run!r}")
    if problems:
        write(record, "publish.json", {"decision": "refused", "problems": problems})
        print("awap publish refused:\n  " + "\n  ".join(problems), flush=True)
        return 1
    try:
        staged, live = relations("awap", args.select, args.state), relations("prod", args.select, args.state)
    except RuntimeError as error:
        write(record, "publish.json", {"decision": "failed", "problems": [str(error)]})
        print(error, flush=True)
        return 1
    if set(staged) != set(live):
        problems.append(f"the awap and prod targets list different table models: {sorted(set(staged) ^ set(live))}")
    # "model" is the unique_id without "model.<package>.": fct_orders, or fct_orders.v2 for a version.
    pairs = [{"model": uid.split(".", 2)[2], "from": staged[uid], "to": live[uid]} for uid in sorted(set(staged) & set(live))]
    if problems:
        write(record, "publish.json", {"decision": "failed", "problems": problems})
        print("\n".join(problems), flush=True)
        return 1
    if not pairs:
        write(record, "publish.json", {"decision": "nothing to publish", "tables": []})
        print("awap publish: the selection has no table model, nothing to publish", flush=True)
        return 0
    result = dbt("run-operation", "awap_publish", "--target", "prod", "--args", json.dumps({"pairs": pairs}))
    out = result.stdout + result.stderr
    print(out[-2000:], flush=True)
    if result.returncode != 0:
        write(record, "publish.json", {"decision": "failed", "problems": [out[-2000:]], "pairs": pairs})
        return 1
    write(record, "publish.json", {"decision": "published", "tables": [p["model"] for p in pairs], "pairs": pairs})
    print(f"awap publish: {len(pairs)} tables published", flush=True)
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("audit")
    a.add_argument("--stage", choices=["input", "output"], required=True)
    a.add_argument("--target", required=True)
    a.add_argument("--record", required=True)
    a.add_argument("--state")
    a.add_argument("checks", nargs="*")
    p = sub.add_parser("publish")
    p.add_argument("--record", required=True)
    p.add_argument("--select")
    p.add_argument("--state")
    args = parser.parse_args(argv)
    return audit(args) if args.command == "audit" else publish(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
