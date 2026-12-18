#!/system/bin/sh
# start_backend.sh - Start the Mordecai backend from app-private runtime
#
# Usage: start_backend.sh <runtime_root> <backend_port> <log_file>
#
# This script is executed within the app-private Linux userspace.
# It must not require root or Termux.

set -e

RUNTIME_ROOT="${1:-/data/data/ai.mordecai.shell/files/mordecai-runtime/active}"
BACKEND_PORT="${2:-8000}"
LOG_FILE="${3:-$RUNTIME_ROOT/backend.log}"

ACTIVE_DIR="$RUNTIME_ROOT"
if [ ! -d "$ACTIVE_DIR" ]; then
    echo "ERROR: runtime active directory not found: $ACTIVE_DIR" >&2
    exit 1
fi

# Locate the backend entrypoint
ENTRYPOINT="$ACTIVE_DIR/bin/mordecai-backend"
if [ ! -x "$ENTRYPOINT" ]; then
    # Fallback: look for a Python entrypoint
    ENTRYPOINT="$ACTIVE_DIR/bin/mordecai-backend.py"
fi

if [ ! -x "$ENTRYPOINT" ] && [ ! -f "$ENTRYPOINT" ]; then
    echo "ERROR: backend entrypoint not found: $ENTRYPOINT" >&2
    exit 1
fi

# Set environment
export MORDECAI_RUNTIME_ROOT="$ACTIVE_DIR"
export MORDECAI_BACKEND_PORT="$BACKEND_PORT"
export PYTHONPATH="$ACTIVE_DIR/lib:$ACTIVE_DIR/lib/python3.12/site-packages:$PYTHONPATH"

# Start the backend, logging to the specified file
nohup "$ENTRYPOINT" --host 127.0.0.1 --port "$BACKEND_PORT" >> "$LOG_FILE" 2>&1 &

echo $! > "$ACTIVE_DIR/backend.pid"
echo "Backend started with PID $(cat "$ACTIVE_DIR/backend.pid") on port $BACKEND_PORT"
