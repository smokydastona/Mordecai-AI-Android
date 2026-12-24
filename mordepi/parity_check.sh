#!/usr/bin/env bash
# Mordecai Engineering — Build Target Parity Verification
# Hard requirement: Windows, Ubuntu, APK, and MordePi use the canonical release
# version in mordepi/VERSION. Package metadata may mirror that value, but must
# never silently drift.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ERRORS=0
fail() {
    echo "FAIL: $*"
    ERRORS=$((ERRORS + 1))
}
ok() { echo "OK: $*"; }

extract_version() {
    awk '$1 == "version:" { print $2; exit }' "$1"
}

semver='^[0-9]+\.[0-9]+\.[0-9]+([.-][0-9A-Za-z.-]+)?$'

echo "=== Mordecai Engineering — Build Target Parity Check ==="

# 1. Resolve and validate the only release-version source.
if [[ ! -f mordepi/VERSION ]]; then
    echo "FAIL: mordepi/VERSION not found"
    exit 1
fi
MORDECAI_VERSION="$(extract_version mordepi/VERSION)"
if [[ -z "$MORDECAI_VERSION" || ! "$MORDECAI_VERSION" =~ $semver ]]; then
    echo "FAIL: mordepi/VERSION has no valid semantic version"
    exit 1
fi
echo "Canonical release version: ${MORDECAI_VERSION}"

# 2. Verify the Python package metadata mirrors the canonical release version.
PYTHON_VERSION="$(awk -F'"' '$1 ~ /^version = / { print $2; exit }' pyproject.toml)"
if [[ "$PYTHON_VERSION" != "$MORDECAI_VERSION" ]]; then
    fail "pyproject.toml version ${PYTHON_VERSION:-<missing>} differs from canonical ${MORDECAI_VERSION}"
else
    ok "Python package metadata matches canonical version ${MORDECAI_VERSION}"
fi

# 3. Verify workflows read the canonical source instead of unrelated defaults.
for file in .github/workflows/ci.yml .github/workflows/build-mordepi-image.yml; do
    if grep -Eq 'mordepi/VERSION|mordepi/\\?VERSION' "$file"; then
        ok "$file reads mordepi/VERSION"
    else
        fail "$file does not read mordepi/VERSION"
    fi
done
if grep -q 'MORDECAI_ANDROID_VERSION_NAME' .github/workflows/ci.yml; then
    ok "Android workflow exposes the canonical version through MORDECAI_ANDROID_VERSION_NAME"
else
    fail "Android workflow does not expose canonical version metadata"
fi
if grep -q 'IMAGE_VERSION=\$canonical_version' .github/workflows/build-mordepi-image.yml; then
    ok "MordePi image workflow uses the canonical version"
else
    fail "MordePi image workflow does not use the canonical version"
fi

# 4. Verify all four target jobs and their required build paths.
for target in mordepi android-shell ubuntu-latest windows-latest; do
    if grep -q "$target" .github/workflows/ci.yml; then ok "ci.yml references ${target}"; else fail "ci.yml does not reference ${target}"; fi
done
if grep -q 'Mordecai_Engineering-' .github/workflows/release.yml; then ok "release.yml produces Mordecai_Engineering APK"; else fail "release.yml does not produce Mordecai_Engineering APK"; fi

# 5. Verify the seven documented MordePi modes and build scripts.
for mode in desktop headless ai-server hive-coordinator development home-assistant garden; do
    if [[ -f "mordepi/modes/${mode}/README.md" ]]; then ok "MordePi mode ${mode} present"; else fail "mordepi/modes/${mode}/README.md missing"; fi
done
for script in mordepi/build-image/build-image.sh mordepi/first-boot/run-first-boot.sh mordepi/update/update.sh mordepi/update/rollback.sh mordepi/plugin-integration/plugin-bridge.sh mordepi/hardware/detect.py mordepi/garden/install-garden.sh mordepi/garden/health-check.sh mordepi/garden/maintenance.sh mordepi/garden/backup-config.sh mordepi/garden/firmware-manager.sh mordepi/garden/restore-config.sh mordepi/garden/garden_control_center.py; do
    if [[ -f "$script" ]]; then ok "${script} present"; else fail "${script} missing"; fi
done

# 6. Ensure MordePi packages the shared core and plugin bridge.
if grep -qE 'mordecai_core|mordecai-plugin' mordepi/build-image/build-image.sh; then ok "MordePi installs the shared Mordecai core"; else fail "MordePi build does not install the shared core"; fi
if grep -q 'mordecai-plugin' mordepi/plugin-integration/plugin-bridge.sh; then ok "MordePi plugin integration references mordecai-plugin"; else fail "MordePi plugin integration is not wired to mordecai-plugin"; fi
if grep -q 'setup_garden_mode' mordepi/build-image/build-image.sh; then ok "Mordeflori build supports garden mode"; else fail "Mordeflori build does not support garden mode"; fi

# 7. Validate scripts and Python syntax.
while IFS= read -r -d '' file; do
    if bash -n "$file"; then ok "${file} shell syntax"; else fail "${file} shell syntax"; fi
done < <(find mordepi -name '*.sh' -print0)
if python3 -m py_compile mordepi/hardware/detect.py; then ok "MordePi Python syntax"; else fail "MordePi Python syntax"; fi
if python3 -m py_compile mordepi/garden/garden_control_center.py; then ok "Garden control center Python syntax"; else fail "Garden control center Python syntax"; fi

echo
if (( ERRORS > 0 )); then
    echo "PARITY CHECK FAILED: ${ERRORS} error(s)."
    exit 1
fi
echo "PARITY CHECK PASSED: Windows, Ubuntu, APK and MordePi share release version ${MORDECAI_VERSION}."
