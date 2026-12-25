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
# sheet's first line whose key names the approval mode: `approval`, then
# spaces, `-`, or `_`, then `mode`, in any letter case, even indented or with
# no colon. With no such line, the default is judgment-only. Only the exact
# line `approval mode: judgment-only` (the key in any letter case, the value
# `judgment-only` as written) selects it. Any other value, a typo, a missing
# colon, or an indented line included, selects confirm-each, the stricter
# mode, so a mistake never asks for less than the user meant.
mode="${DSTACK_APPROVAL_MODE:-}"
if [ -z "$mode" ]; then
  n=$(printf '%s\n' "$normalized" | LC_ALL=C tr '[:upper:]' '[:lower:]' | LC_ALL=C grep -n '^[[:space:]]*approval[[:space:]_-]*mode' | head -n 1 | cut -d: -f1 || true)
  if [ -z "$n" ]; then
    mode=judgment-only
  else
    line=$(printf '%s\n' "$normalized" | sed -n "${n}p")
    case $line in
      *:*) key=${line%%:*}; value=${line#*:} ;;
      *) key=; value= ;;
    esac
    key=$(printf '%s' "$key" | LC_ALL=C tr '[:upper:]' '[:lower:]')
    mode=confirm-each
    if printf '%s' "$key" | LC_ALL=C grep -Eq '^approval[ -]mode *$'; then
      case $value in
        'judgment-only' | ' judgment-only') mode=judgment-only ;;
      esac
    fi
  fi
fi
if [ "$mode" = judgment-only ]; then
  mode_file=approval-judgment-only.md
else
  mode_file=approval-confirm-each.md
fi

cat "${CLAUDE_PLUGIN_ROOT}/hooks/session-start-context.md"
printf '\n'
cat "${CLAUDE_PLUGIN_ROOT}/hooks/$mode_file"
