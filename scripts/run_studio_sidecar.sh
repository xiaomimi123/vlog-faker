#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PORT="${VLOGCRAFT_PORT:-8765}"
WATCHDOG_PID_FILE="$ROOT/output/.studio_watchdog.pid"
SERVER_PID_FILE="$ROOT/output/.studio_server.pid"

# Keep Antigravity's injected PATH first (so `agentapi` is found) while adding Homebrew/system tools
export PATH="${PATH:-}:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONPATH="$ROOT"
export PYTHONUNBUFFERED="1"
export LANG="zh_CN.UTF-8"
export VLOGCRAFT_SIDECAR_MANAGED="1"

mkdir -p "$ROOT/output"

# Gracefully hand over port 8765 if an earlier manual studio_daemon.sh watchdog is still running
if [[ -f "$WATCHDOG_PID_FILE" ]]; then
  wpid="$(cat "$WATCHDOG_PID_FILE" 2>/dev/null || true)"
  rm -f "$WATCHDOG_PID_FILE"
  if [[ -n "$wpid" ]]; then
    kill "$wpid" 2>/dev/null || true
  fi
fi
if [[ -f "$SERVER_PID_FILE" ]]; then
  spid="$(cat "$SERVER_PID_FILE" 2>/dev/null || true)"
  rm -f "$SERVER_PID_FILE"
  if [[ -n "$spid" ]]; then
    kill "$spid" 2>/dev/null || true
  fi
fi
if lsof -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  stale_pids="$(lsof -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -n "$stale_pids" ]]; then
    kill $stale_pids 2>/dev/null || true
    sleep 0.8
  fi
fi

cd "$ROOT"
exec "$ROOT/.venv/bin/python" -c "from pathlib import Path; from vlogcraft.ui.server import run_server; run_server(port=$PORT, workspace_root=Path('$ROOT'))"
