# Upstream Mobile Agent Pattern Register

**Evidence date:** 2026-12-14

This document records independently implemented patterns from external Android/mobile-agent projects. It does not authorize copying source code, assets or licenses that are not compatible with Mordecai.

## Adopted Patterns

| Pattern | Upstream evidence | Mordecai implementation |
|---|---|---|
| Immutable plugin bundle ref | AndroidHarness GitHub plugin sources resolve a chosen ref to an immutable commit before download; updates resolve again. | AndroidHarness lifecycle policy requires immutable source refs and rejects silent background updates. |
| Reviewed bundle import | AndroidHarness lists instructions, skills, MCP servers and hooks before installation. | Existing plugin manifest, lifecycle validator and host-approval policy remain fail-closed. |
| Bounded archive extraction | AndroidHarness caps download, expansion, files, entries and nesting; rejects escaping paths, links and duplicate/special files. | `lifecycle-policy.json` records the reviewed limits and source rules; `validate_androidharness_plugin.py` fails if they change. |
| Namespaced MCP tools | AndroidHarness names local MCP servers by plugin name. | Mordecai manifest/server identity remains `mordecai-diagnostics`. |
| Resumable bounded jobs | AndroidHarness uses resume cards, saved queues and persistent goals/checks. | Mordecai task checkpoints, pause/resume/cancel, snapshot and event evidence remain authoritative. |
| Feature-specific permissions | Andee maps permissions to concrete tools and degrades explicitly. | Mordecai onboarding remains feature-specific and accessibility/microphone/network controls are not startup requirements. |
| Local-only credentials | Andee keeps private notebook data local and hides vault values from model context. | Mordecai credential storage and redaction are kept on-device and excluded from shell/model paths where implemented. |
| Device-aware bug evidence | Andee requires device model, Android version, ROM and logcat for reproduction. | Mordecai device matrix and audit evidence include API, ABI, model and ROM fields. |
| Official Android guidance | Android AI samples and Android skills cover Compose, device AI, security and testing. | Mordecai Android skill and tests align to the official Android/Jetpack surfaces. |

## Rejected or Blocked Patterns

- Unauthenticated LAN command sockets. Andee documents an unauthenticated `0.0.0.0:9008` WebSocket as an known risk; Mordecai rejects that pattern and keeps network surfaces loopback/authenticated.
- Model-only safety gates. Mordecai preserves mechanical policy, permission and approval enforcement instead of treating a prompt as a security boundary.
- Silent background mutation of plugins, runtime or user data. AndroidHarness and Mordecai require explicit source/update review and scoped approval.
- Hard-coded provider keys or secrets. No upstream package keys or credentials are included.
- Claims of offline/local success based on catalog registration. Real inference requires executed evidence.
- Automated physical or accessibility action acceptance. Device-specific behavior remains externally gated.
- Bypass-oriented mobile security instrumentation is not adopted into Mordecai's general Android-control surface. Security testing remains explicitly authorized and separated from user-facing device automation.
- Root/Shizuku graphics-driver switching and target-APK patching are not adopted; they are device-specific privileged/mutating workflows and do not fit the supported-phone baseline.

## Additional repository review — 2026-12-15

| Repository / reviewed ref | License and evidence | Disposition |
|---|---|---|
| [GliTcHZzZ67/mast-orchestrator](https://github.com/GliTcHZzZ67/mast-orchestrator) at `3d8507c549dc87fc37ea824e3a92c5a8d4291552` | GitHub reports no license; README describes a rooted-device Frida security-testing dashboard. | No source reuse. Its security-testing scope includes bypass-oriented instrumentation and conflicts with keeping ordinary Android control allowlisted and non-invasive. No payloads were downloaded or run. |
| [kinnekate-hub/Orchestrator-ai](https://github.com/kinnekate-hub/Orchestrator-ai) at `a1cea6c0326568916be04d6e2b4c54aa3c4e0ffc` | Apache-2.0 metadata; the complete main-branch tree contains only `README.md` and `LICENSE`. README claims no-root AI/MCP Android automation, but implementation and the advertised tool surface cannot be inspected or verified. | No code to adapt or validate. The high-level idea of Android automation remains subject to Mordecai's explicit opt-in, allowlist and approval policies. |
| [ulolol/Ka0SGFX](https://github.com/ulolol/Ka0SGFX) at `ab87e9567254bd1f35d28bada8ba30b50e655bd4` | AGPL-3.0; README describes Qualcomm graphics-driver orchestration, privileged and Shizuku modes, plus target-app patching/instrumentation. | No source reuse because of license and scope. Driver loading, APK mutation and graphics hooks are not needed for Mordecai's policy-bound runtime and are not introduced. |

Mordecai already has an opt-in Android controller with package allowlisting in `src/mordecai/android_control.py`. No new Android automation dependency or tool was justified by these repositories. The separate API 35 Chat composer fix is covered by the emulator audit and does not derive from upstream code.

## License Boundary

- Android AI samples: Apache-2.0 according to repository sample documentation.
- Android skills: Apache-2.0.
- AndroidHarness: MIT.
- Andee: Apache-2.0 with additional redistribution and embedding conditions.

Only independently implemented architecture patterns are retained. Source snippets, assets and upstream branding are not copied into Mordecai.

## Sources

- <https://github.com/topics/mobile-agent>
- <https://github.com/topics/android-ai-assistant>
- <https://github.com/android/ai-samples>
- <https://github.com/topics/ai-android>
- <https://github.com/android/skills>
- <https://github.com/topics/android-automation>
- <https://github.com/kuafuai/andee>
- <https://github.com/Sanuu7/AndroidHarness>
- https://github.com/GliTcHZzZ67/mast-orchestrator
- https://github.com/kinnekate-hub/Orchestrator-ai
- https://github.com/ulolol/Ka0SGFX
