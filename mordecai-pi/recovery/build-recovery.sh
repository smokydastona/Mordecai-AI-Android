#!/usr/bin/env bash
# Mordecai OS — Raspberry Pi Edition recovery image builder
# Creates a minimal recovery image for rollback and system repair.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MORDECAI_PI_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

RECOVERY_NAME="mordecai-pi-recovery"
RECOVERY_IMG="${RECOVERY_NAME}.img"
RECOVERY_COMPRESSED="${RECOVERY_NAME}.img.xz"

log() {
    echo "[recovery] $*"
}

die() {
    echo "[recovery] ERROR: $*" >&2
    exit 1
}

build_recovery() {
    log "Building recovery image..."

    # Create a minimal recovery image (smaller than main image)
    qemu-img create -f raw "${RECOVERY_IMG}" "4G" || die "Failed to create recovery image"

    # Partition recovery image
    parted -s "${RECOVERY_IMG}" mklabel msdos
    parted -s "${RECOVERY_IMG}" mkpart primary fat32 1MiB 257MiB
    parted -s "${RECOVERY_IMG}" set 1 boot on
    parted -s "${RECOVERY_IMG}" mkpart primary ext4 257MiB 100%

    # Attach loop device
    local loop_dev
    loop_dev=$(losetup -fP --show "${RECOVERY_IMG}") || die "Failed to attach loop device"
    sleep 2

    local boot_dev="${loop_dev}p1"
    local root_dev="${loop_dev}p2"

    # Format partitions
    mkfs.vfat -F 32 -n "recovery-boot" "${boot_dev}" || die "Failed to format recovery boot"
    mkfs.ext4 -L "recovery-root" "${root_dev}" || die "Failed to format recovery root"

    # Mount
    mkdir -p /tmp/recovery-boot /tmp/recovery-root
    mount "${root_dev}" /tmp/recovery-root || die "Failed to mount recovery root"
    mount "${boot_dev}" /tmp/recovery-boot || die "Failed to mount recovery boot"

    # Copy minimal Raspberry Pi OS (or use debootstrap)
    # For now, copy from the main image cache if available
    local cache_img="${MORDECAI_PI_DIR}/build-image/cache/raspios.img"
    if [[ -f "${cache_img}" ]]; then
        local src_loop
        src_loop=$(losetup -f --show "${cache_img}") || die "Failed to attach source image"
        sleep 2

        mount "${src_loop}p2" /tmp/rpi-os-root 2>/dev/null || true
        mount "${src_loop}p1" /tmp/rpi-os-boot 2>/dev/null || true

        if [[ -d /tmp/rpi-os-root ]]; then
            rsync -aHx --exclude='/proc' --exclude='/sys' --exclude='/dev' \
                --exclude='/run' --exclude='/tmp' --exclude='/mnt' \
                --exclude='/media' --exclude='/lost+found' \
                /tmp/rpi-os-root/ /tmp/recovery-root/
        fi

        if [[ -d /tmp/rpi-os-boot ]]; then
            rsync -aH /tmp/rpi-os-boot/ /tmp/recovery-boot/
        fi

        umount /tmp/rpi-os-root 2>/dev/null || true
        umount /tmp/rpi-os-boot 2>/dev/null || true
        losetup -d "${src_loop}" 2>/dev/null || true
    fi

    # Add recovery tools
    cat > /tmp/recovery-root/usr/local/bin/mordecai-pi-recover << 'RECOVERY'
#!/usr/bin/env bash
echo "Mordecai Pi Recovery Mode"
echo "Available commands:"
echo "  rollback    - Roll back to previous image version"
echo "  reinstall   - Reinstall Mordecai core"
echo "  repair      - Repair filesystem and configuration"
echo "  reboot      - Reboot into main system"
RECOVERY
    chmod +x /tmp/recovery-root/usr/local/bin/mordecai-pi-recover

    # Unmount
    sync
    umount /tmp/recovery-boot 2>/dev/null || true
    umount /tmp/recovery-root 2>/dev/null || true
    losetup -d "${loop_dev}" 2>/dev/null || true

    # Compress
    xz -z -v -T0 "${RECOVERY_IMG}" || die "Failed to compress recovery image"

    log "Recovery image built: ${RECOVERY_COMPRESSED}"
}

main() {
    build_recovery
}

main "$@"
