#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${MAST_REPO_URL:-https://github.com/m4stanuj/MAST.git}"
INSTALL_DIR="${MAST_HOME:-$HOME/.mast-repo}"
PROFILE="${MAST_PROFILE:-core}"
HOST="${MAST_HOST:-auto}"

if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "Error: Python 3.9+ is required." >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [[ -n "$SCRIPT_DIR" && -f "$SCRIPT_DIR/bootstrap.py" ]]; then
  WORK_DIR="$SCRIPT_DIR"
else
  if ! command -v git >/dev/null 2>&1; then
    echo "Error: git is required for remote installation." >&2
    exit 1
  fi
  if [[ -d "$INSTALL_DIR/.git" ]]; then
    git -C "$INSTALL_DIR" pull --ff-only
  else
    git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"
  fi
  WORK_DIR="$INSTALL_DIR"
fi

exec "$PY" "$WORK_DIR/bootstrap.py" --host "$HOST" --profile "$PROFILE" "$@"
