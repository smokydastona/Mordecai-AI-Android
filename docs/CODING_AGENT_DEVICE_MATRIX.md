# Coding-Agent Device Matrix

| Target | Build Evidence | Runtime Evidence | Verdict |
|---|---|---|---|
| Windows local host | Python 3.12 compile/test/build verified | MCP unittest verified | VERIFIED for local tooling |
| Linux x86-64 | CI workflow configured | CI matrix passing | VERIFIED |
| Linux ARM64 | Workflow not locally exercised | no local device evidence | BLOCKED |
| Android API 29-30 | no local emulator profile | no APK install evidence | BLOCKED |
| Android API 31 | no local emulator profile | no APK install evidence | BLOCKED |
| Android API 33-35 | API 35 emulator `Mordecai_API35` booted and APK installed | API 35 install/launch/permission/reverse/lifecycle smoke passed | VERIFIED for API 35 emulator |
| Galaxy S10e reference | existing shell profile only | no physical acceptance | BLOCKED |
| Termux/proot | scripts exist | no live device execution | BLOCKED |

Physical acceptance requires APK install, process startup, backend supervision, chat request, engineering task creation, MCP connection, diff review, and rollback evidence on the actual device.
