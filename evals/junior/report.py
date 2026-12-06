"""Summarize evals/junior/results into one markdown report section.

Usage: python report.py [results-dir] > summary.md

Per case and ref: checks passed / total (executable checks and reply checks
apart). Per matrix row and ref: checks passed / total over all cases. Per
session: skills loaded, de-mode, the junior path, Noise skills, turns, time,
and the reported cost.
"""
import collections
import glob
import json
import os
import sys

REFS = ["before-a", "after-a", "after-b"]


def load(root):
    cells = {}
    for path in glob.glob(os.path.join(root, "*", "*", "grade.json")):
        d = os.path.dirname(path)
        case, label = os.path.basename(d), os.path.basename(os.path.dirname(d))
        with open(path, encoding="utf-8") as f:
            grade = json.load(f)
        sess = {}
        if os.path.exists(os.path.join(d, "session.json")):
            with open(os.path.join(d, "session.json"), encoding="utf-8") as f:
                sess = json.load(f)
        cells[(case, label)] = (grade["checks"], sess)
    return cells


def frac(checks, kind=None):
    cs = [c for c in checks if kind is None or c["kind"] == kind]
    return f'{sum(c["pass"] for c in cs)}/{len(cs)}' if cs else "-"


def main(root):
    sys.stdout.reconfigure(newline="\n")
    cells = load(root)
    labels = {lbl for _, lbl in cells}
    refs = [r for r in REFS if r in labels] + sorted(labels - set(REFS))  # other labels go last
    cases = sorted({c for c, _ in cells})
    out = ["### Score per case (passed / checks; exec + reply)", "",
           "| case | " + " | ".join(refs) + " |", "| --- |" + " --- |" * len(refs)]
    totals = collections.defaultdict(list)
    for case in cases:
        row = []
        for r in refs:
            if (case, r) not in cells:
                row.append("not run")
                continue
            checks = cells[(case, r)][0]
            totals[r] += checks
            row.append(f"{frac(checks)} ({frac(checks, 'exec')} + {frac(checks, 'reply')})")
        out.append(f"| {case} | " + " | ".join(row) + " |")
    out.append("| all | " + " | ".join(frac(totals[r]) for r in refs) + " |")

    out += ["", "### Score per matrix row (passed / checks over all cases)", "",
            "| row | " + " | ".join(refs) + " |", "| --- |" + " --- |" * len(refs)]
    rows = sorted({c["row"] for checks, _ in cells.values() for c in checks})
    for row in rows:
        line = []
        for r in refs:
            cs = [c for (case, lbl), (checks, _) in cells.items() if lbl == r for c in checks if c["row"] == row]
            line.append(frac(cs))
        out.append(f"| {row} | " + " | ".join(line) + " |")

    out += ["", "### Failed checks", "", "| ref | case | row | check |", "| --- | --- | --- | --- |"]
    for r in refs:
        for case in cases:
            for c in (cells.get((case, r)) or ([], {}))[0]:
                if not c["pass"]:
                    out.append(f'| {r} | {case} | {c["row"]} | `{c["id"]}`: {c["desc"]} |')

    out += ["", "### Sessions", "",
            "| ref | case | skills loaded | de-mode | junior path | Noise | turns | minutes | cost USD |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in refs:
        for case in cases:
            if (case, r) not in cells:
                continue
            s = cells[(case, r)][1]
            res = s.get("result") or {}
            loaded = sorted(set(s.get("skills_invoked", [])) | set(s.get("skills_read", [])))
            mins = f'{(res.get("duration_ms") or 0) / 60000:.1f}'
            cost = f'{res.get("total_cost_usd") or 0:.3f}'
            out.append(f'| {r} | {case} | {", ".join(loaded) or "none"} | {"yes" if s.get("de_mode") else "no"} | '
                       f'{"yes" if s.get("junior_path_opened") else "no"} | {", ".join(s.get("noise_loaded", [])) or "none"} | '
                       f'{res.get("num_turns", "-")} | {mins} | {cost} |')
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"))
