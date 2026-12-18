#!/system/bin/sh
# stop_backend.sh - Stop the Mordecai backend
#
# Usage: stop_backend.sh <runtime_root>

set -e

RUNTIME_ROOT="${1:-/data/data/ai.mordecai.shell/files/mordecai-runtime/active}"
PID_FILE="$RUNTIME_ROOT/backend.pid"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        kill "$PID"
        # Wait up to 10 seconds for graceful shutdown
        for i in $(seq 1 10); do
            if ! kill -0 "$PID" 2>/dev/null; then
                echo "Backend stopped (PID $PID)"
                rm -f "$PID_FILE"
                exit 0
            fi
            sleep 1
        done
        # Force kill if still running
        kill -9 "$PID" 2>/dev/null || true
        echo "Backend force-killed (PID $PID)"
        rm -f "$PID_FILE"
        exit 0
    else
        echo "Backend was not running (stale PID file)"
        rm -f "$PID_FILE"
        exit 0
    fi
else
    echo "No PID file found; backend may not be running"
    exit 0
fi
