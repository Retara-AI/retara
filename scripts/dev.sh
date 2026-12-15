#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
LANDING_DIR="$ROOT_DIR/landing"
AI_DIR="$ROOT_DIR/ai-services"

WITH_AI=false
for arg in "$@"; do
  case "$arg" in
    --with-ai)
      WITH_AI=true
      ;;
    -h|--help)
      echo "Usage: bash scripts/dev.sh [--with-ai]"
      echo "  --with-ai  Also start ai-services on port 8001 if app/main.py exists"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: bash scripts/dev.sh [--with-ai]" >&2
      exit 1
      ;;
  esac
done

# Detect backend Python virtual environment
if [[ -x "$BACKEND_DIR/.venv/Scripts/python.exe" ]]; then
  BACKEND_PY="$BACKEND_DIR/.venv/Scripts/python.exe"
elif [[ -x "$BACKEND_DIR/.venv/Scripts/python" ]]; then
  BACKEND_PY="$BACKEND_DIR/.venv/Scripts/python"
elif [[ -x "$BACKEND_DIR/.venv/bin/python" ]]; then
  BACKEND_PY="$BACKEND_DIR/.venv/bin/python"
else
  echo "Error: backend virtual environment not found." >&2
  echo "Expected $BACKEND_DIR/.venv/Scripts/python (Windows) or $BACKEND_DIR/.venv/bin/python (macOS/Linux)." >&2
  echo "Create it with: cd backend && python -m venv .venv && pip install -r requirements.txt" >&2
  exit 1
fi

# Check that PostgreSQL is listening on port 5432
check_postgres() {
  "$BACKEND_PY" -c "
import socket, sys
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(1.5)
try:
    s.connect(('127.0.0.1', 5432))
    s.close()
    sys.exit(0)
except OSError:
    sys.exit(1)
"
}

if ! check_postgres; then
  echo "Error: PostgreSQL is not reachable on 127.0.0.1:5432." >&2
  echo "Start the database first with: docker compose up -d" >&2
  exit 1
fi

PIDS=()
CLEANED_UP=false

kill_tree() {
  local pid="$1"
  if command -v taskkill >/dev/null 2>&1; then
    local winpid="$pid"
    if [[ -r "/proc/$pid/winpid" ]]; then
      winpid="$(cat "/proc/$pid/winpid" 2>/dev/null || echo "$pid")"
    fi
    taskkill //PID "$winpid" //T //F >/dev/null 2>&1 || true
  else
    pkill -TERM -P "$pid" >/dev/null 2>&1 || true
    kill -TERM "$pid" >/dev/null 2>&1 || true
  fi
}

cleanup() {
  if [[ "$CLEANED_UP" == "true" ]]; then
    return
  fi
  CLEANED_UP=true
  echo ""
  echo "Stopping Retara dev services..."
  for pid in "${PIDS[@]:-}"; do
    kill_tree "$pid"
  done
  local jobs_pids
  jobs_pids="$(jobs -p 2>/dev/null || true)"
  for jpid in $jobs_pids; do
    kill_tree "$jpid"
  done
  if command -v taskkill >/dev/null 2>&1 && command -v netstat >/dev/null 2>&1; then
    local ports="3000|3001|8000"
    if [[ "$WITH_AI" == "true" ]]; then
      ports="3000|3001|8000|8001"
    fi
    local port_pids
    port_pids="$(netstat -ano 2>/dev/null | grep -E ":($ports)[[:space:]].*LISTENING" | awk '{print $NF}' | sort -u || true)"
    for wpid in $port_pids; do
      if [[ -n "$wpid" && "$wpid" != "0" ]]; then
        taskkill //PID "$wpid" //T //F >/dev/null 2>&1 || true
      fi
    done
  fi
  echo "All services stopped."
}

on_signal() {
  cleanup
  exit 0
}

trap on_signal SIGINT SIGTERM
trap cleanup EXIT

prefix_logs() {
  local tag="$1"
  while IFS= read -r line || [[ -n "$line" ]]; do
    printf '[%s] %s\n' "$tag" "$line"
  done
}

start_service() {
  local tag="$1"
  local dir="$2"
  shift 2
  (
    cd "$dir"
    "$@" 2>&1 | prefix_logs "$tag"
  ) &
  PIDS+=("$!")
}

echo "Starting Retara services..."
start_service "api" "$BACKEND_DIR" "$BACKEND_PY" manage.py runserver 8000 --noreload
start_service "app" "$FRONTEND_DIR" npm run dev
start_service "site" "$LANDING_DIR" npm run dev

if [[ "$WITH_AI" == "true" ]]; then
  if [[ -f "$AI_DIR/app/main.py" ]]; then
    if [[ -x "$AI_DIR/.venv/Scripts/python.exe" ]]; then
      AI_PY="$AI_DIR/.venv/Scripts/python.exe"
    elif [[ -x "$AI_DIR/.venv/Scripts/python" ]]; then
      AI_PY="$AI_DIR/.venv/Scripts/python"
    elif [[ -x "$AI_DIR/.venv/bin/python" ]]; then
      AI_PY="$AI_DIR/.venv/bin/python"
    else
      AI_PY="$BACKEND_PY"
    fi
    start_service "ai" "$AI_DIR" "$AI_PY" -m uvicorn app.main:app --port 8001 --reload
  else
    echo "[ai] Skipping ai-services: $AI_DIR/app/main.py not found."
  fi
fi

echo ""
echo "Retara dev servers starting:"
echo "  Landing (site): http://localhost:3001"
echo "  App (frontend): http://localhost:3000"
echo "  API (backend):  http://localhost:8000"
if [[ "$WITH_AI" == "true" && -f "$AI_DIR/app/main.py" ]]; then
  echo "  AI (FastAPI):   http://localhost:8001"
fi
echo "Press Ctrl+C to stop all services."
echo ""

wait
