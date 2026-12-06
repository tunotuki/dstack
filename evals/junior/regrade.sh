#!/usr/bin/env bash
# Grade a finished cell again with the current grader, without a new junior
# session (for a grader fixed after the run).
#
#   evals/junior/regrade.sh <label> <case> <out-root>
#
# Rebuilds the cell's project in one container: the case setup with the clock
# pinned to the cell's setup.json "now" (the loader is seeded, so raw data is
# the same as on the day), then the junior's diff.patch on top. The grader runs
# with the clock pinned to the original grading time (now + the session's
# seconds from junior-exit). SQL the junior wrote that reads the real clock
# (current_date, now()) still sees today.
#
# Writes <out-root>/<label>/<case>/: grade.json, grade.txt, setup.json, and
# setup-same (yes when setup.json equals the stored one). Compare with
# results/<label>/<case>/ and copy over by hand.
set -euo pipefail

label=$1 case_id=$2 root=$3
here=$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))
cell="$here/results/$label/$case_id"
[ -f "$cell/diff.patch" ] || { echo "no $cell/diff.patch" >&2; exit 2; }
out="$root/$label/$case_id"
rm -rf "$out"
mkdir -p "$out"

native() { (cd "$1" && (pwd -W 2>/dev/null || pwd)); }
E=$(native "$here") C=$(native "$cell") O=$(native "$out")

now=$(sed -n 's/^ *"now": *"\([^"]*\)".*/\1/p' "$cell/setup.json")
secs=$(sed -n 's/.*seconds=\([0-9]*\).*/\1/p' "$cell/junior-exit")
[ -n "$now" ] && [ -n "$secs" ] || { echo "cannot read now/seconds from $cell" >&2; exit 2; }

docker run --rm -e DBT_PROFILES_DIR=. -e NOW="$now" -e SECS="$secs" -e CASE="$case_id" \
  -v "$E:/eval:ro" -v "$C:/cell:ro" -v "$O:/out" dstack-junior bash -c '
  set -e
  mkdir -p /tmp/work /tmp/meta && cp -r /eval/base/. /tmp/work/ && cd /tmp/work
  EVAL_NOW="$NOW" python "/eval/cases/$CASE/setup.py" /tmp/work /tmp/meta > /out/setup.log 2>&1
  git apply --whitespace=nowarn /cell/diff.patch
  gnow=$(python -c "import datetime as d,sys; print((d.datetime.fromisoformat(sys.argv[1]) + d.timedelta(seconds=int(sys.argv[2]) + 60)).isoformat())" "$NOW" "$SECS")
  EVAL_NOW="$gnow" python "/eval/cases/$CASE/grade.py" /tmp/work /tmp/meta /out/grade.json /cell/transcript.jsonl > /out/grade.txt 2>&1 || true
  cp /tmp/meta/setup.json /out/setup.json
  if cmp -s /tmp/meta/setup.json /cell/setup.json; then echo yes; else echo no; fi > /out/setup-same'
cat "$out/grade.txt"
echo "setup-same: $(cat "$out/setup-same")"
