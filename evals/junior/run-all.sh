#!/usr/bin/env bash
# Run every case for one label and ref, PARALLEL at a time (default 3).
#   evals/junior/run-all.sh <label> <git-ref> <out-root> [case ...]
set -euo pipefail
label=$1 ref=$2 root=$3
shift 3
here=$(cd "$(dirname "$0")" && pwd)
cases=${*:-dup late pii retry rename stopped newpipe novice}
mkdir -p "$root/$label"
printf '%s\n' $cases | xargs -P "${PARALLEL:-3}" -I{} \
  bash -c "bash '$here/run.sh' {} '$label' '$ref' '$root' > '$root/$label/{}.log' 2>&1; echo '$label/{} done'"
