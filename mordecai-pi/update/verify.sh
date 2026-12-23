#!/usr/bin/env bash
# Mordecai OS — Raspberry Pi Edition update verification script
# Verifies that the current Mordecai installation is healthy after an update.

set -euo pipefail

log() {
    echo "[verify] $*"
}

check_service() {
    if systemctl is-active --quiet mordecai.service 2>/dev/null; then
        log "PASS: Mordecai service is running"
        return 0
    else
        log "FAIL: Mordecai service is not running"
        return 1
    fi
}

check_plugin() {
    if [[ -f /opt/mordecai/plugin/plugin.json ]]; then
        log "PASS: Plugin manifest found"
        return 0
    else
        log "FAIL: Plugin manifest missing"
        return 1
    fi
}

check_mordecai_core() {
    if [[ -f /opt/mordecai/core/main.py ]]; then
        log "PASS: Mordecai core found"
        return 0
    else
        log "FAIL: Mordecai core missing"
        return 1
    fi
}

check_first_boot_complete() {
    if [[ ! -f /etc/mordecai-pi/first-boot/pending ]]; then
        log "PASS: First boot configuration complete"
        return 0
    else
        log "INFO: First boot still pending (expected on new installations)"
        return 0
    fi
}

main() {
    log "=== Mordecai Pi Update Verification ==="

    local failures=0

    check_service || failures=$((failures + 1))
    check_plugin || failures=$((failures + 1))
    check_mordecai_core || failures=$((failures + 1))
    check_first_boot_complete || failures=$((failures + 1))

    if [[ ${failures} -gt 0 ]]; then
        log "Verification failed with ${failures} issue(s)."
        exit 1
    fi

    log "=== Verification passed ==="
    exit 0
}

main "$@"
