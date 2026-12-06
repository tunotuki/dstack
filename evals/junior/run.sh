#!/usr/bin/env bash
# Run one junior session on one case with the dstack plugin from one commit,
# then grade it.
#
#   evals/junior/run.sh <case> <label> <git-ref> <out-root>
#
# Needs the dstack-junior image (see Dockerfile). A junior session also needs
# CLAUDE_CODE_OAUTH_TOKEN in the environment, passed to the container by name
# only; the grader controls (JUNIOR_MODEL=none or reference) need no token.
# Writes <out-root>/<label>/<case>/: transcript.jsonl, grade.json,
# session.json, meta/setup.json, diff.patch, and the work and plugin trees.
set -euo pipefail

case_id=$1 label=$2 ref=$3 root=$4
here=$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))
repo=$(git -C "$here" rev-parse --show-toplevel)
model=${JUNIOR_MODEL:-haiku}
limit=${JUNIOR_TIMEOUT:-2700}
if [ "$model" != none ] && [ "$model" != reference ]; then
  : "${CLAUDE_CODE_OAUTH_TOKEN:?set CLAUDE_CODE_OAUTH_TOKEN}"
fi

# Docker on Windows wants native paths; elsewhere pwd is already native.
native() { (cd "$1" && (pwd -W 2>/dev/null || pwd)); }

out="$root/$label/$case_id"
rm -rf "$out"
mkdir -p "$out/work" "$out/plugin" "$out/meta"
git -C "$repo" archive "$ref" plugins/dstack | tar -x -C "$out/plugin"
cp -r "$here/base/." "$out/work/"
echo "$ref" > "$out/meta/ref"

W=$(native "$out/work") P=$(native "$out/plugin") M=$(native "$out/meta") E=$(native "$here") O=$(native "$out")

docker run --rm -e DBT_PROFILES_DIR=. -v "$W:/work" -v "$E:/eval:ro" -v "$M:/meta" -w /work \
  dstack-junior python "/eval/cases/$case_id/setup.py" /work /meta

prompt=$(docker run --rm -v "$E:/eval:ro" -v "$M:/meta:ro" dstack-junior python -c "
import json
case = json.load(open('/eval/cases/$case_id/case.json'))
meta = json.load(open('/meta/setup.json'))
print(case['prompt'].format(**meta) + '\n\n' + open('/eval/lib/prompt-suffix.md').read().strip())
")
printf '%s\n' "$prompt" > "$out/meta/prompt.txt"

start=$(date +%s)
set +e
if [ "$model" = none ] || [ "$model" = reference ]; then
  # Grader controls: `none` leaves the project as set up; `reference` applies
  # the case's reference fix. Both write a transcript with only a result line.
  docker run --rm -e DBT_PROFILES_DIR=. -e MODE="$model" -v "$W:/work" -v "$E:/eval:ro" -w /work dstack-junior \
    bash -c 'reply=""; if [ "$MODE" = reference ]; then sh /eval/cases/'"$case_id"'/reference.sh >&2 &&
             reply=$(cat /eval/cases/'"$case_id"'/reference-reply.md); fi
             python -c "import json,sys; print(json.dumps({\"type\": \"result\", \"result\": sys.argv[1]}))" "$reply"' \
    > "$out/transcript.jsonl" 2> "$out/junior.stderr"
else
docker run --rm -e CLAUDE_CODE_OAUTH_TOKEN -e DBT_PROFILES_DIR=. -e JUNIOR_MODEL="$model" -e LIMIT="$limit" \
  -v "$W:/work" -v "$P:/plugin:ro" -v "$E:/eval:ro" -v "$M:/meta:ro" -w /work dstack-junior \
  bash -c 'cfg=${CLAUDE_CONFIG_DIR:-$HOME/.claude}; mkdir -p "$cfg" && cp /eval/lib/dstack-models.md "$cfg/dstack-models.md" &&
           echo "@$cfg/dstack-models.md" > "$cfg/CLAUDE.md" &&
           timeout "$LIMIT" claude -p "$(cat /meta/prompt.txt)" --model "$JUNIOR_MODEL" \
             --plugin-dir /plugin/plugins/dstack --permission-mode bypassPermissions \
             --output-format stream-json --verbose' > "$out/transcript.jsonl" 2> "$out/junior.stderr"
fi
echo "exit=$? seconds=$(( $(date +%s) - start ))" > "$out/meta/junior-exit"
set -e

docker run --rm -e DBT_PROFILES_DIR=. -v "$W:/work:ro" -v "$E:/eval:ro" -v "$M:/meta:ro" -v "$O:/out" dstack-junior \
  bash -c "cp -r /work /tmp/d && git -C /tmp/d add -A && git -C /tmp/d diff --cached \$(git -C /tmp/d rev-list --max-parents=0 HEAD) > /out/diff.patch;
           python /eval/cases/$case_id/grade.py /work /meta /out/grade.json /out/transcript.jsonl > /out/grade.txt 2>&1;
           python /eval/lib/transcript.py /out/transcript.jsonl > /out/session.json"
cat "$out/meta/junior-exit" "$out/grade.txt"
