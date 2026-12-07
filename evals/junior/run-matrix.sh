#!/usr/bin/env bash
# Run the whole C1 matrix one cell at a time (one container at a time) and
# copy each finished cell into evals/junior/results/<label>/<case>/.
#
#   evals/junior/run-matrix.sh <out-root> [label=ref ...]
#
# Default refs: before-a=9149a8c after-a=762da91 after-b=59212e2.
# CASES overrides the case list. TRIALS (default 1) runs each cell that many
# times: trial 1 is saved under <label>, trial N under <label>.tN, and
# report.py adds the trials of one ref together. A cell whose results/<label>/<case>/grade.json
# exists is skipped, so an interrupted run resumes where it stopped.
# AFTER_CELL, when set, is run with bash after each cell (for example to
# commit the results). The run stops when Claude Code reports a rate limit; that
# cell is not copied, so the next run starts again from it.
set -euo pipefail
root=$1
shift
here=$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))  # native path for python on Windows
pairs=${*:-before-a=9149a8c after-a=762da91 after-b=59212e2}
cases=${CASES:-dup late pii retry rename stopped newpipe novice}
trials=${TRIALS:-1}
py=${PYTHON:-python}
mkdir -p "$root"

for case_id in $cases; do
  for trial in $(seq 1 "$trials"); do
  for pair in $pairs; do
    label=${pair%%=*} ref=${pair#*=}
    [ "$trial" -gt 1 ] && label="$label.t$trial"
    dest="$here/results/$label/$case_id"
    if [ -f "$dest/grade.json" ]; then echo "skip $label/$case_id"; continue; fi
    echo "run  $label/$case_id ($ref) $(date +%H:%M:%S)"
    bash "$here/run.sh" "$case_id" "$label" "$ref" "$root" > "$root/$label-$case_id.log" 2>&1 || true
    run="$root/$label/$case_id"
    if [ ! -s "$run/grade.json" ]; then echo "  no grade.json; see $root/$label-$case_id.log"; continue; fi
    # Check before copying: a cell cut short by the rate limit must not look done.
    if grep -q '"rate_limit_event".*"status": *"\(rejected\|blocked\)"' "$run/transcript.jsonl" 2>/dev/null; then
      echo "rate limited in $label/$case_id; not saved, stopping"; exit 3
    fi
    "$py" "$here/lib/collect.py" "$run" "$dest"
    rm -rf "$run/work/target" "$run/work/logs"
    tail -n +1 "$dest/junior-exit"
    if [ -n "${AFTER_CELL:-}" ]; then bash -c "$AFTER_CELL" || true; fi
  done
  done
done
