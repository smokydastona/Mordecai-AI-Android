# AndroidHarness AI Parity

Audit source: `https://github.com/Sanuu7/AndroidHarness`

- HEAD: `2fa9aa7f876a581df579b766f745e834241c54e9`
- License: MIT

## Implemented parity

- Skill discovery and precedence for bundled, user and project `SKILL.md` files.
- Disabled/invalid skills are rejected.
- Skill assets are confined to the skill directory.
- Provider key pools with ordered rotation, failed-key cooldown and secret-safe snapshots.
- Provider fallback configuration and paid-provider opt-in metadata.
- Plugin discovery from explicit local roots.
- Workspace/plugin hash-pinned trust records.
- Hash changes invalidate prior plugin approval.
- MCP stdio and loopback/HTTPS HTTP connection primitives.
- Live OpenAI-compatible provider key rotation with failed-key cooldown.
- Measured provider model-catalog discovery over configured Ollama/OpenAI endpoints.
- MCP tools for skill discovery, local plugin runtime trust and measured model catalogs.
- Secret-safe provider and custom-header metadata.
- Approval-gated ZIP plugin archive installation with traversal and workspace confinement.
- Android credential storage AES-GCM behavior covered by JVM tests; production secrets remain Android Keystore-backed.
- Compose Providers and Plugins views consume provider, skill and plugin runtime snapshots.

## Existing Mordecai parity

- OpenAI-compatible, Ollama and llama.cpp routing profiles.
- Tool-calling HTTP execution and classified fallback failures.
- Local rule-based fallback.
- Provider health and capability registries.
- Managed local model catalogs, profiles, asset checksums and routing preferences.
- AndroidHarness diagnostic MCP server and local plugin bundle.
- Remote challenge-response, TLS/mTLS and host approval.
- Engineering task, specialist, memory and verification surfaces.

## Remaining gaps

- Live plugin installation from npm, GitHub, archives or marketplaces is not enabled.
- Plugin-provided language servers and executable bin directories are not activated.
- Native GGUF/Vulkan inference is not physically provisioned; models are catalog/provisioning surfaces only.
- Provider vision/tool-call behavior is not claimed unless measured in Mordecai execution.
- Voice provider implementations vary and remain catalog/health surfaces until physical execution evidence exists.
- Android Keystore migration is partial and is not a claim of credential parity until tested.
- Android screen-control, browser automation and phone-assistant features remain bounded by existing permissions and approval policy.

## Boundaries

No AndroidHarness `FULL_ACCESS`, hidden plugin install, silent update, arbitrary remote mutation or exploit/bypass behavior is adopted. Paid fallback requires explicit opt-in. Plugin activation requires local approval and content hash matching.
