# AndroidHarness Plugin Lifecycle Changelog

## 1.0.0 - 2026-12-18

- Renamed plugin directory `androidharness-mordecai-plugin/` → `mordecai-plugin/` (Git rename, history preserved).
- Replaced diagnostics-only identity `mordecai-diagnostics` v0.2.1 with universal engineering identity `mordecai-engineering` v1.0.0 (semver).
- Retained read-only diagnostics capability as a specialist module (`skills/mordecai-diagnostics/`, MCP server); no diagnostics functionality removed.
- Updated manifest, release metadata, lifecycle policy, and upstream compatibility record to the new identity and plugin root.
- Updated all script, test, CI workflow, and Android app (src/mordecai/main.py) path references.
- Migration compatibility: previous AndroidHarness installation path recorded in docs/plugin/MIGRATION.md (planned).
- Lifecycle validation: verified, acceptanceStatus BLOCKED pending live plugin-manager inspect/install evidence.

## 0.2.1 - 2026-12-14

- Aligned manifest and MCP server semantic versions.
- Added repository-owned accepted manifest policy validation.
- Added MCP registry/schema/dispatch, secret-redaction and blocked-state tests.
- Added pinned plugin-source compatibility metadata.
- Recorded live upstream plugin-manager/install acceptance as BLOCKED until inspect/install evidence exists.
- No installed plugin mutation or approval bypass is implemented.
