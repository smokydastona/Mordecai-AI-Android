#!/usr/bin/env bash
# Mordecai Garden maintenance service
# Runs backups, health checks, and diagnostics on a schedule.
#
# Usage: ./maintenance.sh

set -euo pipefail

GARDEN_CONFIG="/etc/mordepi/garden/garden-config.yaml"
STATE_DIR="/var/lib/mordecai/garden"
LOG_DIR="/var/log/mordecai"
BACKUP_DIR="/var/lib/mordepi/backups"

log() {
    echo "[garden-maintenance] $(date -Iseconds) $*"
}

die() {
    echo "[garden-maintenance] ERROR: $*" >&2
    exit 1
}

check_dependencies() {
    local deps=(curl sha256sum python3)
    local missing=()
    for dep in "${deps[@]}"; do
        if ! command -v "${dep}" &>/dev/null; then
            missing+=("${dep}")
        fi
    done
    if (( ${#missing[@]} > 0 )); then
        die "Missing dependencies: ${missing[*]}"
    fi
}

run_health_check() {
    log "Running greenhouse health check..."
    if [[ -x /usr/local/bin/mordepi/garden/health-check.sh ]]; then
        /usr/local/bin/mordepi/garden/health-check.sh || \
            log "Warning: health check reported issues"
    else
        log "Warning: health-check.sh not found"
    fi
}

run_backup() {
    log "Running garden configuration backup..."
    if [[ -x /usr/local/bin/mordepi/garden/backup-config.sh ]]; then
        /usr/local/bin/mordepi/garden/backup-config.sh || \
            log "Warning: backup reported issues"
    else
        log "Warning: backup-config.sh not found"
    fi
}

collect_diagnostics() {
    log "Collecting garden diagnostics..."
    local diag_dir="${STATE_DIR}/diagnostics"
    mkdir -p "${diag_dir}"

    local diag_file="${diag_dir}/diagnostics-$(date +%Y%m%d-%H%M%S).json"

    python3 - << 'PYEOF' > "${diag_file}"
import json, os, subprocess, datetime
result = {
    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "garden_mode": os.environ.get("MORDECAI_MODE", "unknown"),
    "state_dir": os.environ.get("GARDEN_STATE_DIR", "/var/lib/mordecai/garden"),
}
try:
    state = subprocess.check_output(
        ["curl", "-fsS", "http://127.0.0.1:8000/api/garden/state"],
        stderr=subprocess.DEVNULL, timeout=10
    )
    result["controller_state"] = json.loads(state)
except Exception as exc:
    result["controller_state_error"] = str(exc)
print(json.dumps(result, indent=2))
PYEOF

    chmod 640 "${diag_file}"
    log "Diagnostics written to ${diag_file}"
}

rotate_diagnostics() {
    local retention_days="${1:-30}"
    log "Rotating diagnostics older than ${retention_days} days..."
    find "${STATE_DIR}/diagnostics" -type f -mtime "+${retention_days}" -delete 2>/dev/null || true
}

main() {
    log "Starting Mordecai Garden maintenance run..."
    check_dependencies

    run_health_check
    run_backup
    collect_diagnostics
    rotate_diagnostics 30

    log "Garden maintenance complete."
}

main "$@"
