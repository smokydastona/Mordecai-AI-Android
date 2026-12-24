#!/usr/bin/env bash
# Mordecai Garden health check
# Verifies greenhouse controller reachability, telemetry freshness, and service health.
#
# Usage: ./health-check.sh

set -euo pipefail

GARDEN_CONFIG="/etc/mordepi/garden/garden-config.yaml"
DEFAULTS_ENV="/etc/mordepi/garden/defaults.env"
STATE_DIR="/var/lib/mordecai/garden"
LOG_DIR="/var/log/mordecai"

log() {
    echo "[garden-health] $(date -Iseconds) $*"
}

die() {
    echo "[garden-health] ERROR: $*" >&2
    exit 1
}

load_env() {
    if [[ -f "${DEFAULTS_ENV}" ]]; then
        # shellcheck disable=SC1090
        set -a
        . "${DEFAULTS_ENV}"
        set +a
    fi
}

check_controller_reachable() {
    local base_url="${GREENHOUSE_CONTROLLER_BASE_URL:-}"
    if [[ -z "${base_url}" ]]; then
        log "Warning: GREENHOUSE_CONTROLLER_BASE_URL not configured"
        return 1
    fi

    local url="${base_url%/}/api/state"
    if curl -fsS --max-time 10 "${url}" >/dev/null 2>&1; then
        log "OK: greenhouse controller reachable at ${base_url}"
        return 0
    else
        log "FAIL: greenhouse controller not reachable at ${base_url}"
        return 1
    fi
}

check_telemetry_freshness() {
    local max_age="${GARDEN_MAX_TELEMETRY_AGE_SECONDS:-600}"
    local base_url="${GREENHOUSE_CONTROLLER_BASE_URL:-}"
    if [[ -z "${base_url}" ]]; then
        return 1
    fi

    local now
    now="$(date +%s)"
    local last_update

    last_update="$(curl -fsS --max-time 10 "${base_url%/}/api/state" 2>/dev/null \
        | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d.get("uptime","0"))' 2>/dev/null || echo "0")"

    if [[ "${last_update}" =~ ^[0-9]+$ ]] && (( last_update < max_age )); then
        log "OK: greenhouse telemetry fresh (uptime ${last_update}s)"
        return 0
    else
        log "WARNING: greenhouse telemetry may be stale or unavailable"
        return 1
    fi
}

check_mordecai_service() {
    if systemctl is-active --quiet mordecai.service 2>/dev/null; then
        log "OK: mordecai service running"
    else
        log "WARNING: mordecai service not running"
        return 1
    fi
}

check_garden_service() {
    if systemctl is-active --quiet mordecai-garden.service 2>/dev/null; then
        log "OK: mordecai-garden service running"
    else
        log "WARNING: mordecai-garden service not running"
        return 1
    fi
}

check_plugin_bridge() {
    if systemctl is-active --quiet mordecai-plugin-bridge.service 2>/dev/null; then
        log "OK: mordecai plugin bridge running"
    else
        log "WARNING: mordecai plugin bridge not running"
        return 1
    fi
}

main() {
    log "=== Mordecai Garden Health Check ==="

    load_env

    local failures=0

    check_controller_reachable || failures=$((failures + 1))
    check_telemetry_freshness || failures=$((failures + 1))
    check_mordecai_service || failures=$((failures + 1))
    check_garden_service || failures=$((failures + 1))
    check_plugin_bridge || failures=$((failures + 1))

    if (( failures > 0 )); then
        log "Health check completed with ${failures} issue(s)"
        exit 1
    fi

    log "Health check passed."
    exit 0
}

main "$@"
