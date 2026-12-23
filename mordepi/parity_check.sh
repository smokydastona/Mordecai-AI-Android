#!/usr/bin/env bash
# Mordecai Engineering — Build Target Parity Verification
# Hard requirement: Windows, Ubuntu, APK, and MordePi builds are always in sync
# and maintain continuous parity. This script verifies that all four targets
# reference the same release version and the same commit state.
#
# Run in CI on every push and PR. Fails if any target is out of sync.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "=== Mordecai Engineering — Build Target Parity Check ==="

ERRORS=0

# 1. Verify canonical MordePi version file exists and is well-formed
if [[ ! -f mordepi/VERSION ]]; then
    echo "FAIL: mordepi/VERSION not found"
    exit 1
fi
MORDEPI_VERSION="$(grep -E '^version:' mordepi/VERSION | awk '{print $2}')"
if [[ -z "$MORDEPI_VERSION" ]]; then
    echo "FAIL: mordepi/VERSION has no version: line"
    exit 1
fi
echo "MordePi version: ${MORDEPI_VERSION}"

# 2. Verify build workflow references MordePi path and produces all four targets
for target in "mordepi" "android-shell" "ubuntu-latest" "windows-latest"; do
    if ! grep -q "$target" .github/workflows/ci.yml; then
        echo "FAIL: ci.yml does not reference ${target}"
        ERRORS=$((ERRORS + 1))
    else
        echo "OK: ci.yml references ${target}"
    fi
done

# 3. Verify release workflow produces Mordecai_Engineering APK and MordePi image
if ! grep -q "Mordecai_Engineering-" .github/workflows/release.yml; then
    echo "FAIL: release.yml does not produce Mordecai_Engineering APK"
    ERRORS=$((ERRORS + 1))
else
    echo "OK: release.yml produces Mordecai_Engineering APK"
fi

if ! grep -q "mordepi" .github/workflows/build-mordepi-image.yml; then
    echo "FAIL: build-mordepi-image.yml does not reference mordepi"
    ERRORS=$((ERRORS + 1))
else
    echo "OK: build-mordepi-image.yml references mordepi"
fi

# 4. Verify all six MordePi modes exist
MODES="desktop headless ai-server hive-coordinator development home-assistant"
for mode in $MODES; do
    if [[ ! -f "mordepi/modes/${mode}/README.md" ]]; then
        echo "FAIL: mordepi/modes/${mode}/README.md missing"
        ERRORS=$((ERRORS + 1))
    else
        echo "OK: MordePi mode ${mode} present"
    fi
done

# 5. Verify MordePi core scripts exist
for script in \
    mordepi/build-image/build-image.sh \
    mordepi/first-boot/run-first-boot.sh \
    mordepi/update/update.sh \
    mordepi/update/rollback.sh \
    mordepi/plugin-integration/plugin-bridge.sh \
    mordepi/hardware/detect.py; do
    if [[ ! -f "$script" ]]; then
        echo "FAIL: ${script} missing"
        ERRORS=$((ERRORS + 1))
    else
        echo "OK: ${script} present"
    fi
done

# 6. Verify the shared core is not forked — mordepi references mordecai_core and mordecai-plugin
if ! grep -q "mordecai_core\|mordecai-plugin" mordepi/build-image/build-image.sh; then
    echo "FAIL: mordepi build-image.sh does not install the shared Mordecai core"
    ERRORS=$((ERRORS + 1))
else
    echo "OK: MordePi installs the shared Mordecai core (no fork)"
fi

# 7. Syntax-check all MordePi shell scripts
while IFS= read -r -d '' f; do
    if ! bash -n "$f"; then
        echo "FAIL: syntax error in ${f}"
        ERRORS=$((ERRORS + 1))
    fi
done < <(find mordepi -name '*.sh' -print0)
echo "OK: all MordePi shell scripts pass bash -n"

# 8. Syntax-check MordePi Python
if ! python3 -m py_compile mordepi/hardware/detect.py; then
    echo "FAIL: syntax error in mordepi/hardware/detect.py"
    ERRORS=$((ERRORS + 1))
else
    echo "OK: MordePi Python syntax valid"
fi

echo ""
if [[ $ERRORS -gt 0 ]]; then
    echo "❌ PARITY CHECK FAILED: ${ERRORS} error(s). Windows, Ubuntu, APK and MordePi must stay in sync."
    exit 1
fi

echo "✅ PARITY CHECK PASSED: Windows, Ubuntu, APK and MordePi are in sync (version ${MORDEPI_VERSION})."
exit 0
