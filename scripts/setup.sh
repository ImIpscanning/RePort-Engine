#!/usr/bin/env sh
# RePort Engine setup for Linux/macOS: Python venv + pinned tools (tools.lock.json) + Claude Code config.
#   sh scripts/setup.sh [--optional] [--force] [--tools-dir DIR] [--no-venv] [tool ...]
# Never changes the global PATH or system settings. Downloads only pinned URLs and checks sha256.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
OPT=""; VENV=1; TOOLS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --optional) OPT="$OPT --optional" ;;
    --force) OPT="$OPT --force" ;;
    --no-venv) VENV=0 ;;
    --tools-dir) shift; printf '{"tools_dir": "%s"}\n' "$1" > report.local.json; echo "Tools dir: $1" ;;
    *) TOOLS="$TOOLS $1" ;;
  esac; shift
done
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then PY=$c; break; fi
done
[ -n "$PY" ] || { echo "Python >= 3.11 not found (apt install python3 / brew install python)"; exit 1; }
if [ "$VENV" = 1 ]; then
  [ -d .venv ] || "$PY" -m venv .venv
  PY="$ROOT/.venv/bin/python"
  "$PY" -m pip install --disable-pip-version-check -q -e ".[assets]"
fi
rc=0
# shellcheck disable=SC2086
"$PY" -m report setup $TOOLS $OPT || rc=$?
"$PY" scripts/gen_claude_config.py >/dev/null
"$PY" scripts/doctor.py || true
[ "$rc" = 0 ] || { echo "Some tools failed to install (see JSON above)."; exit 1; }
echo "Done. Try: $PY -m report pipeline examples/platformer output/platformer"
