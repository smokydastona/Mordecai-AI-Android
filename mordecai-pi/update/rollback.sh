#!/usr/bin/env bash
# Mordecai OS — Raspberry Pi Edition rollback script
# Restores the system to the previous known-good state.

set -euo pipefail

BACKUP_DIR="/var/lib/mordecai-pi/backups"

log() {
    echo "[rollback] $*"
}

die() {
    echo "[rollback] ERROR: $*" >&2
    exit 1
}

check_root() {
    if [[ $EUID -ne 0 ]]; then
        die "This script must be run as root (use sudo)"
    fi
}

main() {
    check_root

    local backup_file="${BACKUP_DIR}/latest"

    if [[ ! -f "${backup_file}" ]]; then
        die "No backup found. Cannot roll back."
    fi

    local backup_path
    backup_path="$(cat "${backup_file}")"

    log "Rolling back to backup: ${backup_path}"

    # Stop Mordecai service
    systemctl stop mordecai.service 2>/dev/null || true

    # Restore user data and configuration
    if [[ -d "${backup_path}/var/lib/mordecai" ]]; then
        cp -a "${backup_path}/var/lib/mordecai"/* /var/lib/mordecai/ 2>/dev/null || true
        log "Restored /var/lib/mordecai"
    fi

    if [[ -d "${backup_path}/etc/mordecai-pi" ]]; then
        cp -a "${backup_path}/etc/mordecai-pi"/* /etc/mordecai-pi/ 2>/dev/null || true
        log "Restored /etc/mordecai-pi"
    fi

    # Restart Mordecai
    systemctl start mordecai.service || true

    log "Rollback complete. Mordecai service restarted."
}

main "$@"
