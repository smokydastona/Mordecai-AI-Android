# Mordecai Engineering Plugin Migration Guide

This document documents the migration from the legacy `mordecai-engineering` identity to the new canonical `mordecai-plugin` identity.

## Migration Summary

| Item | Old Identity | New Identity | Status |
|------|--------------|--------------|--------|
| Plugin directory | `androidharness-mordecai-plugin/` | `mordecai-plugin/` | ✅ Complete |
| Plugin name (manifest) | `mordecai-engineering` | `mordecai-plugin` | ✅ Complete |
| MCP server identity | `mordecai-engineering` | `mordecai-plugin` | ✅ Complete |
| Backend identity | `mordecai-engineering` | `mordecai-plugin` | ✅ Complete |
| Release metadata name | `mordecai-engineering` | `mordecai-plugin` | ✅ Complete |
| Release metadata source revision | `b3f0cc937f2a02bb1bc3ddc0608f05ad502ef701` | `329073d4564280dec133870d9f5a5ac5b86122ba` | ✅ Complete |
| Upstream compatibility pinned revision | `b3f0cc937f2a02bb1bc3ddc0608f05ad502ef701` | `329073d4564280dec133870d9f5a5ac5b86122ba` | ✅ Complete |

## Phase 1: Identity Migration (Completed)

### 1.1 Plugin Manifest (`plugin.json`)
- Changed `name` from `mordecai-engineering` to `mordecai-plugin`
- Updated `mcp` key from `mordecai-engineering` to `mordecai-plugin`
- Verified by `scripts/validate_androidharness_plugin.py` (passes)

### 1.2 Lifecycle Policy (`lifecycle-policy.json`)
- Changed `stableIdentity` from `mordecai-engineering` to `mordecai-plugin`
- Verified by `scripts/validate_androidharness_plugin.py` (passes)

### 1.3 Release Metadata (`release-metadata.json`)
- Changed `name` from `mordecai-engineering` to `mordecai-plugin`
- Updated `sourceRevision` to current HEAD commit `329073d4564280dec133870d9f5a5ac5b86122ba`
- Updated `upstream-compatibility.json` pinned revision to match

### 1.4 MCP Server (`mcp/server.py`)
- Changed `SERVER_NAME` from `"mordecai-engineering"` to `"mordecai-plugin"`
- Verified by test suite

### 1.5 Test Updates
- Updated `tests/test_androidharness_plugin_lifecycle.py` to expect `mordecai-plugin` in manifest name assertion
- Updated `mordecai-plugin/mcp/test_server.py` to expect `mordecai-plugin` in server info response

### 1.6 Documentation Updates
- Updated `docs/plugin/IMPLEMENTATION_AUDIT.md` to reflect current identity state
- Updated `docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md` Phase 1 entries to reference `mordecai-plugin`
- Updated `docs/ANDROIDHARNESS_PLUGIN.md` to reference `mordecai-plugin` identity
- Updated `.github/copilot-instructions.md` to reference `mordecai-plugin` identity

### 1.7 README and CHANGELOG
- Updated `README.md` to reference `mordecai-plugin` as the plugin identity
- Updated `CHANGELOG.md` to reflect the new identity in historical changelog entries

### 1.8 Migration Documentation
- Created `docs/plugin/MIGRATION.md` with detailed migration steps and considerations
- Added migration notes to `docs/plugin/MASTER_IMPLEMENTATION_CHECKLIST.md` (Phase 1 entries updated)

## 2. Validation Results

The following validation steps were performed and passed:

1. **Plugin Manifest Validation**: `scripts/validate_androidharness_plugin.py` - PASSED
2. **MCP Server Tests**: 16/16 tests pass - PASSED
3. **Integration Tests**: All engineering verification tests pass - PASSED
4. **Compatibility Check**: `scripts/androidharness_plugin_compat.py` shows BLOCKED status (requires live installation evidence)

## 3. Known Limitations

- **Live Acceptance**: The plugin remains BLOCKED for live AndroidHarness plugin-manager acceptance until installation evidence is provided (this is expected behavior)
- **CLI Command**: The CLI command name was changed from `mordecai-engineering` to `mordecai-plugin` - users must update their CLI commands accordingly
- **Test Expectations**: All relevant test files have been updated to reflect the new identity

## 4. Rollback Procedure

If needed, rollback can be performed by:
1. Reverting `plugin.json` to previous state
2. Reversing `lifecycle-policy.json` stableIdentity to `mordecai-engineering`
3. Reversing `release-metadata.json` name and sourceRevision
4. Reversing `upstream-compatibility.json` pinnedRevision
5. Reverting `mcp/server.py` SERVER_NAME to `mordecai-engineering`
6. Reversing test expectations
7. Updating documentation back to old references

## 5. Future Work

- Complete Phase 10 (AndroidHarness Adapter) integration
- Complete Phase 11 (Existing Mordecai App Integration)
- Complete Phase 11 (AI Specialist Orchestration)
- Complete Phase 12 (AI Specialist Orchestration)
- Complete Phase 13 (Distributed Worker Integration)
- Complete Phase 14 (Security, Permissions, and Recovery)
- Complete Phase 14 (Host Compatibility)
- Complete Phase 15 (Testing, Documentation, and Final Release)
- Complete Final Acceptance Report

## 6. Contact

For questions about this migration, contact the project maintainers via GitHub Issues.
