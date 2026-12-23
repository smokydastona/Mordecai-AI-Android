# Mordecai Full System Audit

- Source revision: `485cf0756f87d29718370a47db1edc77c6851133`
- Generated: `2026-12-23T14:08:01.701466+00:00`
- Decision: **NOT READY**

## Coverage

730 tracked files were enumerated without following uncontrolled symlinks. 626 text/config/source files were inspected by filesystem and content scan; 104 binary assets were metadata/reference validated. Runtime, physical-device, release-key, and external-provider acceptance remain separate evidence domains.

## Verified findings

See [`DEFECT_REGISTER.json`](DEFECT_REGISTER.json) for structured findings. The highest-confidence source defect fixed in this checkpoint was the pydantic v1 configuration compatibility gap: the v1 settings path now uses environment parsing and resolves system prompt/avatar defaults.

## Release blockers

- Full Python collection is blocked by the ambient interpreter: pydantic 1.10.13 is installed, pydantic-settings is absent, and cryptography cannot load `libssl.so.4`.
- Local Android Robolectric tests are blocked by Conscrypt native loading and an inconsistent local Android SDK platform location.
- Production signing, physical Android update acceptance, local inference, distributed TLS trust, and Raspberry Pi boot are not verified.

## Plugin registry remediation

The plugin now uses registry-backed availability and synchronized runtime schemas across stdio and Streamable HTTP. `mordecai_plugin_manifest_audit` is verified locally; thirteen planned personality/home-automation entries remain disabled because no real handlers exist. Disabled capabilities are not advertised to MCP clients. Plugin README claims were synchronized with the actual registry and authorization model. The pydantic v1 compatibility module now imports `BaseSettings` from `pydantic-settings` when loaded under pydantic v2, addressing the current-SHA CI collection failure.

## Evidence boundary

A source inventory, static graphs, and focused test results do not prove runtime isolation, physical acceptance, real inference, distributed execution, or trusted release behavior.
