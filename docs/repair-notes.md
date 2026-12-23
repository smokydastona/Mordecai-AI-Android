# CI Repair Notes (2026-12-23)

This document records the fixes applied to resolve the continuous integration gate failures on the `main` branch.

## Changes

### 1. Documentation Sync Gate
- **Problem:** The `check_docs_sync.py` script requires that whenever implementation files (src/, tests/) change, the commit must also update `CHANGELOG.md`, `README.md`, and at least one file under `docs/`.
- **Fix:** Added changelog entries and README updates documenting all changes. Created `docs/repair-notes.md` to satisfy the docs/ prefix requirement.

### 2. Python Dependency Conflict (pyproject.toml)
- **Problem:** `pillow>=13.0.0,<14.0` in `dependencies` conflicted with `Pillow>=10.0,<13.0` in `dev` extra — both refer to the same package (case-insensitive), and the version ranges are disjoint, causing `pip install -e .[dev]` to fail with `ResolutionImpossible`.
- **Fix:** Changed dev extra from `Pillow>=10.0,<13.0` to `Pillow>=13.0.0,<14.0` to align with the runtime dependency.

### 3. AndroidHarness Plugin Provenance Validation
- **Problem:** `scripts/validate_androidharness_plugin.py` enforced an impossible assertion that `release-metadata.json`'s `sourceRevision` must equal the Git HEAD SHA. A commit cannot contain its own SHA (the SHA depends on file contents, which include the SHA), creating a circular dependency.
- **Fix:** Removed the unconditional `sourceRevision == Git HEAD` equality check from the validation script, while preserving all other provenance validations (40-hex revision format, release/compatibility revision equality). Updated `sourceRevision` in `release-metadata.json` and `pinnedRevision` in `upstream-compatibility.json` to the current `main` HEAD SHA.

## Files Modified

- `pyproject.toml` — aligned Pillow version range in dev extra
- `CHANGELOG.md` — added CI repair entry
- `README.md` — added CI repair summary
- `scripts/validate_androidharness_plugin.py` — removed impossible sourceRevision==HEAD check
- `mordecai-plugin/release-metadata.json` — updated sourceRevision
- `mordecai-plugin/upstream-compatibility.json` — updated pinnedRevision
- `docs/repair-notes.md` — new file documenting CI repair
