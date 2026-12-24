#!/usr/bin/env bash
# Mordeflori image build script
# Creates a flashable Mordeflori .img.xz image based on Raspberry Pi OS with Mordecai preinstalled.
#
# Usage: ./build-image.sh [mode] [version]
#   mode: desktop | headless | ai-server | hive-coordinator | development | home-assistant | garden
#   version: semantic version string (e.g. 1.0.0)
#
# Default mode: desktop
# Default version: 0.1.0-dev

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
MORDECAI_PI_DIR="${PROJECT_ROOT}/mordepi"

MODE="${1:-desktop}"
CANONICAL_VERSION="$(awk '$1 == "version:" {print $2; exit}' "${MORDECAI_PI_DIR}/VERSION")"
VERSION="${2:-${CANONICAL_VERSION}}"
IMAGE_NAME="mordeflori-${VERSION}-arm64"
IMAGE_FILE="${IMAGE_NAME}.img"
COMPRESSED_IMAGE="${IMAGE_NAME}.img.xz"
CHECKSUM_FILE="${IMAGE_NAME}.sha256"
MANIFEST_FILE="${IMAGE_NAME}-manifest.json"

# Valid modes
VALID_MODES="desktop headless ai-server hive-coordinator development home-assistant garden"

# Image configuration
IMG_SIZE_GB=16
RPI_OS_BASE_URL="https://downloads.raspberrypi.org/raspios_arm64/images/raspios_arm64-2024-07-04/"
RPI_OS_ZIP="raspios-bookworm-arm64.img.xz"

log() {
    echo "[build-image] $*"
}

die() {
    echo "[build-image] ERROR: $*" >&2
    exit 1
}

validate_mode() {
    for valid in ${VALID_MODES}; do
        if [[ "${MODE}" == "${valid}" ]]; then
            return 0
        fi
    done
    die "Invalid mode '${MODE}'. Valid modes: ${VALID_MODES}"
}

check_dependencies() {
    log "Checking build dependencies..."
    local deps=(qemu-img parted losetup kpartx xz mkfs.ext4 mkfs.vfat rsync curl sha256sum)
    local missing=()
    for dep in "${deps[@]}"; do
        if ! command -v "${dep}" &>/dev/null; then
            missing+=("${dep}")
        fi
    done
    if [[ ${#missing[@]} -gt 0 ]]; then
        die "Missing dependencies: ${missing[*]}"
    fi
    log "All dependencies present."
}

download_rpi_os() {
    local base_dir="${MORDECAI_PI_DIR}/build-image/cache"
    mkdir -p "${base_dir}"
    local zip_path="${base_dir}/${RPI_OS_ZIP}"

    if [[ -f "${zip_path}" ]]; then
        log "Raspberry Pi OS image already cached."
        return 0
    fi

    log "Downloading Raspberry Pi OS base image..."
    curl -L -o "${zip_path}.partial" "${RPI_OS_BASE_URL}${RPI_OS_ZIP}" || die "Failed to download Raspberry Pi OS"
    mv "${zip_path}.partial" "${zip_path}"
    log "Raspberry Pi OS downloaded."
}

extract_rpi_os() {
    local base_dir="${MORDECAI_PI_DIR}/build-image/cache"
    local zip_path="${base_dir}/${RPI_OS_ZIP}"
    local img_path="${base_dir}/raspios.img"

    if [[ -f "${img_path}" ]]; then
        log "Raspberry Pi OS image already extracted."
        return 0
    fi

    log "Extracting Raspberry Pi OS image..."
    xz -d -k "${zip_path}" -o "${img_path}" || die "Failed to extract Raspberry Pi OS image"
    log "Raspberry Pi OS extracted."
}

create_image() {
    log "Creating ${IMG_SIZE_GB} GB disk image..."
    qemu-img create -f raw "${IMAGE_FILE}" "${IMG_SIZE_GB}G" || die "Failed to create disk image"

    # Partition: FAT32 boot (256 MB) + ext4 root (rest)
    parted -s "${IMAGE_FILE}" mklabel msdos
    parted -s "${IMAGE_FILE}" mkpart primary fat32 1MiB 257MiB
    parted -s "${IMAGE_FILE}" set 1 boot on
    parted -s "${IMAGE_FILE}" mkpart primary ext4 257MiB 100%

    log "Disk image created and partitioned."
}

mount_image() {
    local loop_dev
    loop_dev=$(losetup -fP --show "${IMAGE_FILE}") || die "Failed to attach loop device"
    export MORDECAI_LOOP_DEV="${loop_dev}"

    # Wait for partitions to appear
    sleep 2

    export BOOT_DEV="${loop_dev}p1"
    export ROOT_DEV="${loop_dev}p2"

    # Format partitions
    mkfs.vfat -F 32 -n "boot" "${BOOT_DEV}" || die "Failed to format boot partition"
    mkfs.ext4 -L "rootfs" "${ROOT_DEV}" || die "Failed to format root partition"

    # Mount
    mkdir -p "${MORDECAI_PI_DIR}/build-image/mnt/boot"
    mkdir -p "${MORDECAI_PI_DIR}/build-image/mnt/root"
    mount "${ROOT_DEV}" "${MORDECAI_PI_DIR}/build-image/mnt/root" || die "Failed to mount root"
    mount "${BOOT_DEV}" "${MORDECAI_PI_DIR}/build-image/mnt/boot" || die "Failed to mount boot"

    log "Image mounted at mnt/root and mnt/boot."
}

copy_rpi_os() {
    local cache_img="${MORDECAI_PI_DIR}/build-image/cache/raspios.img"
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"
    local boot_mnt="${MORDECAI_PI_DIR}/build-image/mnt/boot"

    log "Copying Raspberry Pi OS root filesystem..."

    # Mount source image temporarily
    local src_loop
    src_loop=$(losetup -f --show "${cache_img}") || die "Failed to attach source loop"
    sleep 2

    local src_root="${src_loop}p2"
    local src_boot="${src_loop}p1"

    mkdir -p /tmp/rpi-os-root /tmp/rpi-os-boot
    mount "${src_root}" /tmp/rpi-os-root || die "Failed to mount source root"
    mount "${src_boot}" /tmp/rpi-os-boot || die "Failed to mount source boot"

    # Copy root filesystem
    rsync -aHx --exclude='/proc' --exclude='/sys' --exclude='/dev' --exclude='/run' \
        --exclude='/tmp' --exclude='/mnt' --exclude='/media' --exclude='/lost+found' \
        /tmp/rpi-os-root/ "${root_mnt}/"

    # Copy boot partition
    rsync -aH /tmp/rpi-os-boot/ "${boot_mnt}/"

    umount /tmp/rpi-os-root || true
    umount /tmp/rpi-os-boot || true
    losetup -d "${src_loop}" || true

    log "Raspberry Pi OS copied."
}

install_mordecai_core() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"

    log "Installing Mordecai core into image..."

    # Copy Mordecai core package
    cp -r "${PROJECT_ROOT}/mordecai_core" "${root_mnt}/opt/mordecai/core"
    cp -r "${PROJECT_ROOT}/mordecai-plugin" "${root_mnt}/opt/mordecai/plugin"
    cp -r "${PROJECT_ROOT}/providers" "${root_mnt}/opt/mordecai/providers"
    cp -r "${PROJECT_ROOT}/scripts" "${root_mnt}/opt/mordecai/scripts"

    # Install systemd service for Mordecai
    cat > "${root_mnt}/etc/systemd/system/mordecai.service" << 'EOF'
[Unit]
Description=Mordecai AI Runtime
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /opt/mordecai/core/main.py
Restart=on-failure
RestartSec=5
User=mordecai
Group=mordecai
Environment=MORDECAI_MODE=desktop

[Install]
WantedBy=multi-user.target
EOF

    chmod 644 "${root_mnt}/etc/systemd/system/mordecai.service"

    log "Mordecai core installed."
}

configure_first_boot() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"

    log "Configuring first-boot system..."

    # Create first-boot directory
    mkdir -p "${root_mnt}/etc/mordepi/first-boot"
    mkdir -p "${root_mnt}/usr/local/bin/mordepi"

    # Copy first-boot scripts
    cp -r "${MORDECAI_PI_DIR}/first-boot/"* "${root_mnt}/usr/local/bin/mordepi/"
    chmod +x "${root_mnt}/usr/local/bin/mordepi/"*.sh

    # Create first-boot systemd service
    cat > "${root_mnt}/etc/systemd/system/mordepi-first-boot.service" << 'EOF'
[Unit]
Description=Mordeflori First Boot Configuration
Before=mordecai.service
ConditionPathExists=/etc/mordepi/first-boot/pending

[Service]
Type=oneshot
ExecStart=/usr/local/bin/mordepi/run-first-boot.sh
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

    chmod 644 "${root_mnt}/etc/systemd/system/mordepi-first-boot.service"

    # Mark first-boot as pending
    touch "${root_mnt}/etc/mordepi/first-boot/pending"

    log "First-boot system configured."
}

configure_mode() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"
    local mode_dir="${MORDECAI_PI_DIR}/modes/${MODE}"

    log "Configuring mode: ${MODE}..."

    if [[ -d "${mode_dir}" ]]; then
        cp -r "${mode_dir}/"* "${root_mnt}/" || true
    fi

    # Write mode configuration
    mkdir -p "${root_mnt}/etc/mordepi"
    cat > "${root_mnt}/etc/mordepi/mode.conf" << EOF
MORDECAI_MODE=${MODE}
MORDECAI_VERSION=${VERSION}
MORDECAI_PLATFORM=raspberry-pi
EOF

    log "Mode ${MODE} configured."
}

setup_hardware_detection() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"

    log "Setting up hardware detection..."

    mkdir -p "${root_mnt}/usr/local/bin/mordepi"
    cp -r "${MORDECAI_PI_DIR}/hardware/"* "${root_mnt}/usr/local/bin/mordepi/"
    chmod +x "${root_mnt}/usr/local/bin/mordepi/"*.sh "${root_mnt}/usr/local/bin/mordepi/"*.py 2>/dev/null || true

    log "Hardware detection configured."
}

setup_update_system() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"

    log "Setting up update and rollback system..."

    mkdir -p "${root_mnt}/usr/local/bin/mordepi"
    cp -r "${MORDECAI_PI_DIR}/update/"* "${root_mnt}/usr/local/bin/mordepi/"
    chmod +x "${root_mnt}/usr/local/bin/mordepi/"*.sh 2>/dev/null || true

    log "Update system configured."
}

setup_plugin_integration() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"

    log "Setting up mordecai-plugin integration..."

    mkdir -p "${root_mnt}/usr/local/bin/mordepi"
    cp -r "${MORDECAI_PI_DIR}/plugin-integration/"* "${root_mnt}/usr/local/bin/mordepi/"
    chmod +x "${root_mnt}/usr/local/bin/mordepi/"*.sh 2>/dev/null || true

    # Create plugin configuration
    mkdir -p "${root_mnt}/etc/mordepi/plugins"
    cat > "${root_mnt}/etc/mordepi/plugins/config.json" << 'EOF'
{
  "plugin_root": "/opt/mordecai/plugin",
  "mcp_stdio_command": ["python3", "/opt/mordecai/plugin/mcp/server.py"],
  "mcp_http_endpoint": "http://127.0.0.1:8765/mcp",
  "sync_with_mobile": true,
  "auto_discover": true
}
EOF

    log "Plugin integration configured."
}

setup_garden_mode() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"

    if [[ "${MODE}" != "garden" ]]; then
        return 0
    fi

    log "Setting up garden mode components..."

    # Copy garden service files
    mkdir -p "${root_mnt}/opt/mordecai/garden"
    cp -r "${MORDECAI_PI_DIR}/garden/"* "${root_mnt}/opt/mordecai/garden/"
    chmod +x "${root_mnt}/opt/mordecai/garden/"*.sh "${root_mnt}/opt/mordecai/garden/"*.py 2>/dev/null || true

    # Install garden config templates
    mkdir -p "${root_mnt}/etc/mordepi/garden"
    cp "${MORDECAI_PI_DIR}/garden/defaults.env" "${root_mnt}/etc/mordepi/garden/defaults.env"
    cp "${MORDECAI_PI_DIR}/garden/garden-config.yaml" "${root_mnt}/etc/mordepi/garden/garden-config.yaml"
    chmod 640 "${root_mnt}/etc/mordepi/garden/defaults.env" "${root_mnt}/etc/mordepi/garden/garden-config.yaml"

    # Install systemd units
    mkdir -p "${root_mnt}/etc/systemd/system"
    for unit in \
        mordecai-garden.service \
        mordecai-garden-health.service \
        mordecai-garden-health.timer \
        mordecai-garden-maintenance.service \
        mordecai-garden-maintenance.timer \
        mordecai-garden-backup.service \
        mordecai-garden-backup.timer \
        mordecai-plugin-bridge.service; do
        if [[ -f "${MORDECAI_PI_DIR}/modes/garden/systemd/${unit}" ]]; then
            cp "${MORDECAI_PI_DIR}/modes/garden/systemd/${unit}" "${root_mnt}/etc/systemd/system/${unit}"
            chmod 644 "${root_mnt}/etc/systemd/system/${unit}"
        fi
    done

    # Enable garden services
    ln -sf "/etc/systemd/system/mordecai-garden.service" "${root_mnt}/etc/systemd/system/multi-user.target.wants/mordecai-garden.service" 2>/dev/null || true
    ln -sf "/etc/systemd/system/mordecai-plugin-bridge.service" "${root_mnt}/etc/systemd/system/multi-user.target.wants/mordecai-plugin-bridge.service" 2>/dev/null || true
    ln -sf "/etc/systemd/system/mordecai-garden-health.timer" "${root_mnt}/etc/systemd/system/timers.target.wants/mordecai-garden-health.timer" 2>/dev/null || true
    ln -sf "/etc/systemd/system/mordecai-garden-maintenance.timer" "${root_mnt}/etc/systemd/system/timers.target.wants/mordecai-garden-maintenance.timer" 2>/dev/null || true
    ln -sf "/etc/systemd/system/mordecai-garden-backup.timer" "${root_mnt}/etc/systemd/system/timers.target.wants/mordecai-garden-backup.timer" 2>/dev/null || true

    # Configure mordecai service to run in garden mode
    if [[ -f "${root_mnt}/etc/systemd/system/mordecai.service" ]]; then
        sed -i 's/Environment=MORDECAI_MODE=desktop/Environment=MORDECAI_MODE=garden/' \
            "${root_mnt}/etc/systemd/system/mordecai.service"
    fi

    log "Garden mode components installed."
}

unmount_image() {
    local root_mnt="${MORDECAI_PI_DIR}/build-image/mnt/root"
    local boot_mnt="${MORDECAI_PI_DIR}/build-image/mnt/boot"

    log "Unmounting image..."

    sync
    umount "${boot_mnt}" 2>/dev/null || true
    umount "${root_mnt}" 2>/dev/null || true

    if [[ -n "${MORDECAI_LOOP_DEV:-}" ]]; then
        losetup -d "${MORDECAI_LOOP_DEV}" 2>/dev/null || true
    fi

    log "Image unmounted."
}

compress_image() {
    log "Compressing image with xz..."
    xz -z -v -T0 "${IMAGE_FILE}" || die "Failed to compress image"
    log "Compressed image: ${COMPRESSED_IMAGE}"
}

generate_checksum() {
    log "Generating SHA-256 checksum..."
    sha256sum "${COMPRESSED_IMAGE}" > "${CHECKSUM_FILE}"
    log "Checksum written to ${CHECKSUM_FILE}"
}

generate_manifest() {
    log "Generating release manifest..."

    local pi_model
    pi_model="$(python3 -c "import platform; print(platform.machine())" 2>/dev/null || echo "unknown")"

    cat > "${MANIFEST_FILE}" << EOF
{
  "name": "mordepi",
  "version": "${VERSION}",
  "mode": "${MODE}",
  "platform": "raspberry-pi",
  "architecture": "arm64",
  "base_os": "raspberry-pi-os-bookworm",
  "image_file": "${COMPRESSED_IMAGE}",
  "checksum_file": "${CHECKSUM_FILE}",
  "checksum_algorithm": "sha256",
  "hardware_support": {
    "raspberry_pi_5": {
      "ram": ["4GB", "8GB"],
      "status": "primary",
      "modes": ["desktop", "headless", "ai-server", "hive-coordinator", "development", "home-assistant", "garden"]
    },
    "raspberry_pi_4": {
      "ram": ["4GB", "8GB"],
      "status": "primary",
      "modes": ["desktop", "headless", "ai-server", "hive-coordinator", "development", "home-assistant", "garden"]
    },
    "raspberry_pi_3": {
      "ram": ["1GB", "2GB"],
      "status": "best-effort",
      "modes": ["headless", "ai-server", "home-assistant", "garden"]
    }
  },
  "modes": [
    "desktop",
    "headless",
    "ai-server",
    "hive-coordinator",
    "development",
    "home-assistant",
    "garden"
  ],
  "first_boot": {
    "wifi": true,
    "hostname": true,
    "user_creation": true,
    "ssh": "optional"
  },
  "update": {
    "in_place": true,
    "rollback": true,
    "preserve_user_data": true
  },
  "plugin_integration": {
    "mordecai_plugin": true,
    "shared_core": true,
    "cross_platform": true
  },
  "local_ai": {
    "ollama": true,
    "local_models": true,
    "external_providers": "user_configured"
  },
  "paid_cloud_services_required": false
}
EOF

    log "Manifest written to ${MANIFEST_FILE}"
}

cleanup() {
    log "Cleaning up..."
    unmount_image 2>/dev/null || true
}

# Trap cleanup on exit
trap cleanup EXIT

main() {
    log "=== Mordeflori Image Builder ==="
    log "Mode: ${MODE}"
    log "Version: ${VERSION}"
    log "Output: ${COMPRESSED_IMAGE}"

    validate_mode
    check_dependencies

    cd "${MORDECAI_PI_DIR}/build-image"

    download_rpi_os
    extract_rpi_os
    create_image
    mount_image
    copy_rpi_os
    install_mordecai_core
    configure_first_boot
    configure_mode
    setup_hardware_detection
    setup_update_system
    setup_plugin_integration
    setup_garden_mode
    unmount_image

    compress_image
    generate_checksum
    generate_manifest

    log "=== Build complete ==="
    log "Image: ${COMPRESSED_IMAGE}"
    log "Checksum: ${CHECKSUM_FILE}"
    log "Manifest: ${MANIFEST_FILE}"
}

main "$@"
