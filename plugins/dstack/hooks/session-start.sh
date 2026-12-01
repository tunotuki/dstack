#!/bin/sh
set -eu

# Claude Code's hooks file passes the runtime name. dstack ships to Claude
# Code only, so any other value is a wiring mistake and fails loudly.
runtime="${1:-}"
if [ "$runtime" != claude ]; then
  echo "session-start.sh: unknown runtime '${1:-}' (expected claude)" >&2
  exit 2
fi

sheet="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/dstack-models.md"
# A sheet committed with the project replaces the user's in that project.
# Claude Code may start in a subdirectory, so look at the repository root.
if [ -n "${CLAUDE_PROJECT_DIR:-}" ]; then
  root=$(git -C "$CLAUDE_PROJECT_DIR" rev-parse --show-toplevel 2>/dev/null) || root=$CLAUDE_PROJECT_DIR
  [ ! -f "$root/.claude/dstack-models.md" ] || sheet="$root/.claude/dstack-models.md"
fi
reader="${CLAUDE_PLUGIN_ROOT}/skills/setup-dstack/scripts/read-sheet.sh"

# A sheet that cannot be decoded counts as missing, so injection stays on.
if [ -f "$sheet" ] && [ -r "$sheet" ] && normalized=$(sh "$reader" "$sheet"); then
  :
else
  normalized=
fi
# DSTACK_SESSION_HOOK=off reaches sessions whose home starts empty, such as
# Claude Code cloud sessions, where no user sheet survives.
if [ "${DSTACK_SESSION_HOOK:-}" = off ] || printf '%s\n' "$normalized" | grep -qx 'session hook: off'; then
  exit 0
fi

cat "${CLAUDE_PLUGIN_ROOT}/hooks/session-start-context.md"
