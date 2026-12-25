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

# The approval mode is DSTACK_APPROVAL_MODE when it is not empty, else the
# sheet's first line that starts with `approval mode:`. With neither, the
# default is judgment-only. Only the exact value `judgment-only` selects it.
# Any other value, a typo included, selects confirm-each, the stricter mode,
# so a mistake never asks for less than the user meant.
mode="${DSTACK_APPROVAL_MODE:-}"
if [ -z "$mode" ]; then
  line=$(printf '%s\n' "$normalized" | grep '^approval mode:' | head -n 1 || true)
  case $line in
    '') mode=judgment-only ;;
    'approval mode: judgment-only') mode=judgment-only ;;
    *) mode=confirm-each ;;
  esac
fi
if [ "$mode" = judgment-only ]; then
  mode_file=approval-judgment-only.md
else
  mode_file=approval-confirm-each.md
fi

cat "${CLAUDE_PLUGIN_ROOT}/hooks/session-start-context.md"
printf '\n'
cat "${CLAUDE_PLUGIN_ROOT}/hooks/$mode_file"
