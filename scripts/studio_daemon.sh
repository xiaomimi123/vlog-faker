#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PORT="${VLOGCRAFT_PORT:-8765}"
LOG="$ROOT/output/.studio_server.log"
WATCHDOG_PID_FILE="$ROOT/output/.studio_watchdog.pid"
SERVER_PID_FILE="$ROOT/output/.studio_server.pid"

export PATH="${PATH:-}:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONPATH="$ROOT"
export PYTHONUNBUFFERED="1"
export LANG="zh_CN.UTF-8"

lan_ip() {
  local ip
  ip="$(ipconfig getifaddr en0 2>/dev/null || true)"
  if [[ -z "$ip" ]]; then
    ip="$(ipconfig getifaddr en1 2>/dev/null || true)"
  fi
  if [[ -z "$ip" ]]; then
    ip="$(ifconfig 2>/dev/null | awk '/inet / && $2 != "127.0.0.1" && $2 !~ /^198\.18\./ {print $2; exit}' || true)"
  fi
  echo "${ip:-127.0.0.1}"
}

print_urls() {
  local ip
  ip="$(lan_ip)"
  echo "本机地址:   http://127.0.0.1:$PORT"
  echo "局域网地址: http://$ip:$PORT"
}

is_alive() {
  local f="$1"
  [[ -f "$f" ]] && kill -0 "$(cat "$f" 2>/dev/null)" 2>/dev/null
}

start_daemon() {
  mkdir -p "$ROOT/output"
  if is_alive "$WATCHDOG_PID_FILE" && lsof -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "VlogCraft Studio 已在常驻运行中。"
    print_urls
    return 0
  fi

  # Clean stale listeners on target port before starting
  if lsof -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    local old_pids
    old_pids="$(lsof -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null || true)"
    if [[ -n "$old_pids" ]]; then
      kill $old_pids 2>/dev/null || true
      sleep 1
    fi
  fi

  echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting VlogCraft Studio watchdog on port $PORT" >> "$LOG"

  nohup env \
    ROOT="$ROOT" \
    PORT="$PORT" \
    LOG="$LOG" \
    WATCHDOG_PID_FILE="$WATCHDOG_PID_FILE" \
    SERVER_PID_FILE="$SERVER_PID_FILE" \
    PATH="$PATH" \
    PYTHONPATH="$ROOT" \
    PYTHONUNBUFFERED="1" \
    LANG="zh_CN.UTF-8" \
    ANTIGRAVITY_LS_ADDRESS="${ANTIGRAVITY_LS_ADDRESS:-}" \
    ANTIGRAVITY_CSRF_TOKEN="${ANTIGRAVITY_CSRF_TOKEN:-}" \
    ANTIGRAVITY_PROJECT_ID="${ANTIGRAVITY_PROJECT_ID:-}" \
    bash -c '
      echo $$ > "$WATCHDOG_PID_FILE"
      trap "if [[ -f \"$SERVER_PID_FILE\" ]]; then kill \"$(cat \"$SERVER_PID_FILE\")\" 2>/dev/null || true; fi; rm -f \"$SERVER_PID_FILE\" \"$WATCHDOG_PID_FILE\"; exit 0" TERM INT
      while [[ -f "$WATCHDOG_PID_FILE" ]]; do
        if [[ -f "$LOG" ]] && [[ "$(stat -f%z "$LOG" 2>/dev/null || echo 0)" -gt 10485760 ]]; then
          mv -f "$LOG" "${LOG}.1" 2>/dev/null || true
        fi
        echo "[$(date "+%Y-%m-%d %H:%M:%S")] Launching run_server on :$PORT" >> "$LOG"
        "$ROOT/.venv/bin/python" -c "from pathlib import Path; from vlogcraft.ui.server import run_server; run_server(port=$PORT, workspace_root=Path(\"$ROOT\"))" >> "$LOG" 2>&1 &
        spid=$!
        echo "$spid" > "$SERVER_PID_FILE"
        wait "$spid" || true
        if [[ ! -f "$WATCHDOG_PID_FILE" ]]; then
          break
        fi
        echo "[$(date "+%Y-%m-%d %H:%M:%S")] Server exited unexpectedly; restarting in 2s..." >> "$LOG"
        sleep 2
      done
    ' </dev/null >>"$LOG" 2>&1 &

  disown 2>/dev/null || true

  for _ in {1..15}; do
    if lsof -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "VlogCraft Studio 常驻守护已启动。"
      print_urls
      echo "日志文件:   $LOG"
      return 0
    fi
    sleep 0.4
  done

  echo "警告：启动超时，请检查日志：$LOG" >&2
  tail -n 20 "$LOG" >&2 || true
  exit 1
}

stop_daemon() {
  local wpid="" spid=""
  [[ -f "$WATCHDOG_PID_FILE" ]] && wpid="$(cat "$WATCHDOG_PID_FILE" 2>/dev/null || true)"
  [[ -f "$SERVER_PID_FILE" ]] && spid="$(cat "$SERVER_PID_FILE" 2>/dev/null || true)"
  rm -f "$WATCHDOG_PID_FILE" "$SERVER_PID_FILE"
  if [[ -n "$wpid" ]]; then
    kill "$wpid" 2>/dev/null || true
  fi
  if [[ -n "$spid" ]]; then
    kill "$spid" 2>/dev/null || true
  fi
  local rem
  rem="$(lsof -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null || true)"
  if [[ -n "$rem" ]]; then
    kill $rem 2>/dev/null || true
  fi
  sleep 0.6
  echo "VlogCraft Studio 已停止。"
}

status_daemon() {
  local running=0
  if is_alive "$WATCHDOG_PID_FILE"; then
    echo "守护进程:   运行中 (PID $(cat "$WATCHDOG_PID_FILE"))"
    running=1
  else
    echo "守护进程:   未运行"
  fi
  if is_alive "$SERVER_PID_FILE"; then
    echo "服务进程:   运行中 (PID $(cat "$SERVER_PID_FILE"))"
    running=1
  else
    echo "服务进程:   未运行"
  fi
  lsof -iTCP:"$PORT" -sTCP:LISTEN || echo "端口 $PORT: 未监听"
  print_urls
  echo "日志文件:   $LOG"
  return $(( running == 1 ? 0 : 1 ))
}

case "${1:-status}" in
  start) start_daemon ;;
  stop) stop_daemon ;;
  restart) stop_daemon; start_daemon ;;
  status) status_daemon ;;
  *)
    echo "用法: $0 {start|stop|restart|status}" >&2
    exit 2
    ;;
esac
