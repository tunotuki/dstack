"""Summarize evals/junior/results into one markdown report section.

Usage: python report.py [results-dir] > summary.md

A cell run more than once (label `<ref>.t2`, `<ref>.t3`; see run-matrix.sh
TRIALS) counts every trial: scores add up over the trials, and a cell with
more than one trial shows "(N trials)". Per case and ref: checks passed /
total (executable checks and reply checks apart). Per matrix row and ref:
checks passed / total over all cases and trials. Per ref: how many sessions
loaded a dstack skill, de-mode, or the guided path. Per session: skills
loaded, de-mode, the guided path, Noise skills, turns, time, and the
reported cost.
"""
import collections
import glob
import json
import os
import re
import sys

REFS = ["before-a", "after-a", "after-b"]


def split_label(label):
    """'after-b.t2' -> ('after-b', 2); a label without a suffix is trial 1."""
    m = re.fullmatch(r"(.+)\.t(\d+)", label)
    return (m.group(1), int(m.group(2))) if m else (label, 1)


def load(root):
    """{(case, ref): [(trial, checks, session), ...]} in trial order."""
    cells = collections.defaultdict(list)
    for path in sorted(glob.glob(os.path.join(root, "*", "*", "grade.json"))):
        d = os.path.dirname(path)
        case, label = os.path.basename(d), os.path.basename(os.path.dirname(d))
        ref, trial = split_label(label)
        with open(path, encoding="utf-8") as f:
            grade = json.load(f)
        sess = {}
        if os.path.exists(os.path.join(d, "session.json")):
            with open(os.path.join(d, "session.json"), encoding="utf-8") as f:
                sess = json.load(f)
        cells[(case, ref)].append((trial, grade["checks"], sess))
    return {k: sorted(v, key=lambda t: t[0]) for k, v in cells.items()}


def pooled(trials):
    return [c for _, checks, _ in trials for c in checks]


def frac(checks, kind=None):
    cs = [c for c in checks if kind is None or c["kind"] == kind]
    return f'{sum(c["pass"] for c in cs)}/{len(cs)}' if cs else "-"


def loaded_skills(s):
    return sorted(set(s.get("skills_invoked", [])) | set(s.get("skills_read", [])))


def main(root):
    sys.stdout.reconfigure(newline="\n")
    cells = load(root)
    labels = {ref for _, ref in cells}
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
            trials = cells[(case, r)]
            checks = pooled(trials)
            totals[r] += checks
            n = f" ({len(trials)} trials)" if len(trials) > 1 else ""
            row.append(f"{frac(checks)} ({frac(checks, 'exec')} + {frac(checks, 'reply')}){n}")
        out.append(f"| {case} | " + " | ".join(row) + " |")
    out.append("| all | " + " | ".join(frac(totals[r]) for r in refs) + " |")

    out += ["", "### Score per matrix row (passed / checks over all cases and trials)", "",
            "| row | " + " | ".join(refs) + " |", "| --- |" + " --- |" * len(refs)]
    rows = sorted({c["row"] for trials in cells.values() for c in pooled(trials)})
    for row in rows:
        line = []
        for r in refs:
            cs = [c for (case, ref), trials in cells.items() if ref == r for c in pooled(trials) if c["row"] == row]
            line.append(frac(cs))
        out.append(f"| {row} | " + " | ".join(line) + " |")

    out += ["", "### Failed checks", "", "| ref | trial | case | row | check |", "| --- | --- | --- | --- | --- |"]
    for r in refs:
        for case in cases:
            for trial, checks, _ in cells.get((case, r), []):
                for c in checks:
                    if not c["pass"]:
                        out.append(f'| {r} | {trial} | {case} | {c["row"]} | `{c["id"]}`: {c["desc"]} |')

    out += ["", "### Routing per ref (sessions that did it / sessions)", "",
            "| ref | any dstack skill | de-mode | guided path | Noise | sessions |",
            "| --- | --- | --- | --- | --- | --- |"]
    for r in refs:
        sess = [s for (case, ref), trials in cells.items() if ref == r for _, _, s in trials]
        out.append(f'| {r} | {sum(bool(loaded_skills(s)) for s in sess)} | {sum(bool(s.get("de_mode")) for s in sess)} | '
                   f'{sum(bool(s.get("junior_path_opened")) for s in sess)} | '
                   f'{sum(bool(s.get("noise_loaded")) for s in sess)} | {len(sess)} |')

    out += ["", "### Sessions", "",
            "| ref | trial | case | skills loaded | de-mode | guided path | Noise | turns | minutes | cost USD |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in refs:
        for case in cases:
            for trial, _, s in cells.get((case, r), []):
                res = s.get("result") or {}
                mins = f'{(res.get("duration_ms") or 0) / 60000:.1f}'
                cost = f'{res.get("total_cost_usd") or 0:.3f}'
                out.append(f'| {r} | {trial} | {case} | {", ".join(loaded_skills(s)) or "none"} | '
                           f'{"yes" if s.get("de_mode") else "no"} | {"yes" if s.get("junior_path_opened") else "no"} | '
                           f'{", ".join(s.get("noise_loaded", [])) or "none"} | {res.get("num_turns", "-")} | {mins} | {cost} |')
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"))
