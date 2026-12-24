#!/usr/bin/env bash
# Mordecai Garden configuration restore
# Restores garden configuration from a backup.
#
# Usage: ./restore-config.sh [backup-path]

set -euo pipefail

CONFIG_DIR="/etc/mordepi/garden"
STATE_DIR="/var/lib/mordecai/garden"
BACKUP_DIR="/var/lib/mordepi/backups"

log() {
    echo "[garden-restore] $(date -Iseconds) $*"
}

die() {
    echo "[garden-restore] ERROR: $*" >&2
    exit 1
}

main() {
    local backup_path="${1:-}"

    if [[ -z "${backup_path}" ]]; then
        if [[ -f "${BACKUP_DIR}/latest" ]]; then
            backup_path="$(cat "${BACKUP_DIR}/latest")"
        fi
    fi

    if [[ -z "${backup_path}" || ! -d "${backup_path}" ]]; then
        die "No backup path specified and no latest backup found"
    fi

    log "Restoring garden configuration from ${backup_path}..."

    if [[ -d "${backup_path}/config" ]]; then
        cp -a "${backup_path}/config"/* "${CONFIG_DIR}/" 2>/dev/null || \
            log "Warning: could not restore configuration files"
    fi

    if [[ -d "${backup_path}/state" ]]; then
        cp -a "${backup_path}/state"/* "${STATE_DIR}/" 2>/dev/null || \
            log "Warning: could not restore state files"
    fi

    log "Restore complete. Restart garden service to apply."
}

main "$@"
