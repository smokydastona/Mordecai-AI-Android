# Mobile AI and Security Upstream Audit

Date: 2026-12-14

This audit inspected seven upstream repositories for safe patterns that can improve Mordecai. It did not copy exploit payloads, destructive device workflows or prohibited privileged behavior.

## Repository Evidence

| Repository | HEAD | License | Result |
|---|---|---|---|
| `ElXavi07/xeraxapp` | `41ec7ee61c6c4e098c5ef4e316b708eecd560035` | Apache-2.0 | Typed ADB/Fastboot and exact-device patterns reviewed; implemented independently |
| `DarkRideApp/DarkRide` | `26cc74e001750457e233a213e5b3ab8eaabe7bc7` | AGPL-3.0 | Provider/MCP/plugin/device abstractions reviewed; source not copied due licensing and policy boundaries |
| `DIYgod/pinky` | `0782f49525b55df6240613aa8d072721707ad060` | Apache-2.0 | Argument-bound approval, strictest-wins policy, call budgets, leases and stable screen patterns adopted conceptually |
| `peterrichardc/petest-ai-android` | `04a166400b3600b9e8f49c0985af8db65c87f8b0` | No license stated | Local Ollama and bounded read-only analysis patterns reviewed; implementation excluded pending explicit licensing permission |
| `zinja-coder/apktool-mcp-server` | `12bb33134af905923a0a58643dcc35fd694ad6f6` | Apache-2.0 | Workspace/path validation, pagination, allowlisted external execution and APK decode/build concepts independently implemented |
| `Yhoanes/antigravity-android` | `aa5cc0af5f7be065a65a016fbbc2f8eede6cf9b4` | Custom derivative/non-commercial | Read-only design survey only; source not adopted |
| `morluto/rea` | `8484551fbb1d00cafe77460425f727d003ccb4d3` | MIT | Origin-authorized CDP targets, browser execution cancellation and owned resource lease patterns independently implemented |

## Adopted Patterns

- Session/device/lease/tool/argument-digest approval bindings.
- Single-use decisions and 60-second default approval expiry.
- Strictest-wins policy evaluation across allow, ask and deny rules.
- Non-overlapping named resource leases with heartbeat, expiry and owner identity.
- Browser/CDP target authorization bounded to approved origins or exact file paths.
- Workspace-confined APK decode/build with explicit authorization and SHA-256 evidence.
- Paginated decoded-project smali search with bounded result sizes.
- Browser execution cancellation and cleanup boundaries for future Playwright/CDP integrations.

## Exclusions

- Unlicensed or custom-license source adoption.
- APK analysis as third-party abuse or secret extraction.
- Frida payload staging or hidden instrumentation.
- Traffic capture against targets without explicit authorization.
- Arbitrary shell execution or privileged-screen bypass.
- Exploit payload acquisition, mutation or execution.
- Bootloader unlock, firmware flash, partition write or userdata erase.
- Plugin, provider or remote-host self-authorization of destructive operations.

## Physical and Upstream Boundaries

These changes add policy and process primitives; they do not prove that a real device, apktool binary, browser endpoint or remote host is available. Live acceptance requires authorized test hardware and actual commands/artifacts.
