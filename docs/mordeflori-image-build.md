# Mordeflori Garden Image Build

## Purpose

Build Mordecai's Raspberry Pi OS distribution for greenhouse automation as a first-class Linux distribution on Raspberry Pi OS. It shares the same Mordecai core and plugin infrastructure as the mobile and desktop deployments.

## Workflow

`.github/workflows/build-mordeflori-image.yml`

### Triggers

- Tagged pushes matching `v*` publish tagged releases through GitHub Releases.
- Pull requests touching `mordepi/**` or the workflow itself run validation without publishing.
- Manual `workflow_dispatch` runs can override the version and always build in `garden` mode.

### Build behavior

- `BUILD_MODE` is always `garden`.
- Version resolves from `mordepi/VERSION`, which is the canonical source shared by Ubuntu, Windows, APK, MordePi, and Mordeflori targets.
- Tagged builds reject versions that differ from `mordepi/VERSION`.
- Outputs:
  - `mordepi/build-image/mordeflori-<version>-arm64.img.xz`
  - `mordepi/build-image/mordeflori-<version>-sha256.txt`
  - `mordepi/build-image/mordeflori-<version>-manifest.json`
- QEMU ARM emulation performs a smoke-test boot of the image.
- PR and manual runs upload diagnostic artifacts instead of publishing releases.

## Canonical version source

All build targets derive their version from `mordepi/VERSION`:

```
version: 1.0.0
```

No target may independently override this value. The parity job (`mordepi/parity_check.sh`) verifies workflow consistency against this source.

## Verified behavior

- `mordepi/build-image/build-image.sh garden <version>` builds the image.
- Dependencies required on the build host include `qemu-img`, `parted`, `losetup`, `kpartx`, `xz`, `mkfs.ext4`, `mkfs.vfat`, `rsync`, `curl`, `sha256sum`, `git`, `python3`, and `python3-pip`.
- Boot verification runs `qemu-system-arm` against the uncompressed image, device tree, and kernel assets.
- Checksums are generated with `sha256sum` and published alongside the image.
- Tagged releases use `gh release create` and never overwrite an existing release without explicit action.

## Limitations

- Raspberry Pi hardware boot is not verified by CI; QEMU smoke testing is the automated gate.
- Signed production release testing requires release-signing secrets and manual approval; it is not part of the normal push workflow.
