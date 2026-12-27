#!/usr/bin/env bash
# Sets up the research vault in this folder. Nothing outside it changes unless you pass --everywhere.
#
#   ./setup.sh                 install the assistant here
#   ./setup.sh --everywhere    also let every Claude Code chat use this vault, from any folder
set -euo pipefail
cd "$(dirname "$0")"
vault="$PWD"
python="$vault/.assistant/.venv/bin/python"

say() { printf '%s\n' "$*"; }
stop() { printf '%s\n' "$*" >&2; exit 1; }

case "${1:-}" in "" | --everywhere) ;; *) sed -n '2,5p' "$0" | cut -c3-; exit 1 ;; esac
case "$(uname -s)" in Darwin | Linux) ;; *) stop "This runs on macOS and Linux. On Windows, use WSL." ;; esac

say "Installing the assistant…"
if command -v uv >/dev/null; then
  uv sync --quiet --project .assistant
else
  found=""
  for p in python3.12 python3.13 python3.14 python3; do
    if command -v "$p" >/dev/null && "$p" -c 'import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 14))'; then found="$p"; break; fi
  done
  [ -n "$found" ] || stop "It needs uv (https://docs.astral.sh/uv) or Python 3.12, 3.13 or 3.14."
  "$found" -m venv .assistant/.venv
  "$found" - <<'PY' | "$python" -m pip install --quiet --disable-pip-version-check -r /dev/stdin
import tomllib
print("\n".join(tomllib.load(open(".assistant/pyproject.toml", "rb"))["project"]["dependencies"]))
PY
fi
"$python" -W ignore .assistant/cli.py waiting >/dev/null || stop "The assistant didn't start. Please open an issue with the message above."
say "✓ The assistant works."

if ! command -v claude >/dev/null; then
  say "! Claude Code isn't installed. You can read and collect papers without it, but not have them explained: https://claude.com/claude-code"
elif [ "${1:-}" = "--everywhere" ]; then
  if (cd / && claude mcp get research) >/dev/null 2>&1; then      # from /, so this folder's own .mcp.json doesn't count
    say "! Claude Code already has a server called \"research\", so it was left alone."
  else
    claude mcp add --scope user research -- "$python" "$vault/.assistant/server.py" >/dev/null
    say "✓ Every Claude Code chat can now use this vault."
  fi
  skills="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"
  for s in .claude/skills/paper*; do
    name="$(basename "$s")"
    if [ -e "$skills/$name" ]; then say "! You already have a skill called /$name, so it was left alone."; continue; fi
    mkdir -p "$skills/$name"
    while IFS= read -r line || [ -n "$line" ]; do printf '%s\n' "${line//\`.assistant/\`$vault/.assistant}"; done <"$s/SKILL.md" >"$skills/$name/SKILL.md"
  done
  say "✓ Skills: /paper, /paper-ask, /paper-connect, /paper-build, /paper-animate, /paper-recall"
fi

say ""
say "Now open this folder in Obsidian: Open folder as vault → $vault"
say "Choose \"Trust author and enable plugins\" when it asks."
