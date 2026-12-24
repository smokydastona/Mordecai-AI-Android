#!/usr/bin/env bash
# Mordecai Garden configuration backup
# Backs up garden configuration, state, and firmware provenance before changes.
#
# Usage: ./backup-config.sh [label]

set -euo pipefail

CONFIG_DIR="/etc/mordepi/garden"
STATE_DIR="/var/lib/mordecai/garden"
LOG_DIR="/var/log/mordecai"
BACKUP_DIR="/var/lib/mordepi/backups"

log() {
    echo "[garden-backup] $(date -Iseconds) $*"
}

die() {
    echo "[garden-backup] ERROR: $*" >&2
    exit 1
}

main() {
    local label="${1:-manual}"
    local timestamp
    timestamp="$(date +%Y%m%d-%H%M%S)"
    local backup_path="${BACKUP_DIR}/garden-backup-${timestamp}-${label}"

    log "Starting garden configuration backup..."

    mkdir -p "${BACKUP_DIR}"
    mkdir -p "${backup_path}"

    # Back up configuration
    if [[ -d "${CONFIG_DIR}" ]]; then
        log "Backing up configuration..."
        cp -a "${CONFIG_DIR}" "${backup_path}/config" 2>/dev/null || \
            log "Warning: could not back up ${CONFIG_DIR}"
    fi

    # Back up state
    if [[ -d "${STATE_DIR}" ]]; then
        log "Backing up state..."
        cp -a "${STATE_DIR}" "${backup_path}/state" 2>/dev/null || \
            log "Warning: could not back up ${STATE_DIR}"
    fi

    # Record manifest
    cat > "${backup_path}/manifest.json" << EOF
{
  "label": "${label}",
  "timestamp": "$(date -Iseconds)",
  "config_dir": "${CONFIG_DIR}",
  "state_dir": "${STATE_DIR}",
  "backup_dir": "${BACKUP_DIR}",
  "created_by": "mordecai-garden-backup"
}
EOF

    chmod 640 "${backup_path}/manifest.json"
    log "Backup complete: ${backup_path}"
    echo "${backup_path}" > "${BACKUP_DIR}/latest"

    # Rotate old backups (keep last 10)
    local count
    count="$(find "${BACKUP_DIR}" -maxdepth 1 -type d -name 'garden-backup-*' | wc -l)"
    if (( count > 10 )); then
        find "${BACKUP_DIR}" -maxdepth 1 -type d -name 'garden-backup-*' -printf '%T@ %p\n' \
            | sort -n | head -n -10 | cut -d' ' -f2- | xargs -r rm -rf
        log "Rotated old backups, keeping latest 10"
    fi
}

main "$@"
