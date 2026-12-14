# Coding-Agent Device Matrix

| Target | Build Evidence | Runtime Evidence | Verdict |
|---|---|---|---|
| Windows local host | Python 3.12 compile/test/build verified | MCP unittest verified | VERIFIED for local tooling |
| Linux x86-64 | CI workflow configured | CI rerun required | BLOCKED/awaiting final run |
| Linux ARM64 | Workflow not locally exercised | no local device evidence | BLOCKED |
| Android API 29-30 | no SDK/device | no APK install evidence | BLOCKED |
| Android API 31 | no SDK/device | no APK install evidence | BLOCKED |
| Android API 33-35 | CI has Android SDK platform 35 configured | local SDK absent; APK not built locally | BLOCKED |
| Galaxy S10e reference | existing shell profile only | no physical acceptance | BLOCKED |
| Termux/proot | scripts exist | no live device execution | BLOCKED |

Physical acceptance requires APK install, process startup, backend supervision, chat request, engineering task creation, MCP connection, diff review, and rollback evidence on the actual device.
