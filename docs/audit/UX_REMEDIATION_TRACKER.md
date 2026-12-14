# UX Remediation Tracker

| ID | Severity | Problem | Reproduction | Root cause | Planned correction | Status | Verification |
|---|---|---|---|---|---|---|---|
| UX-001 | P1 | Lower navigation destinations could be unreachable on 320x640 | Open drawer on API 35 emulator; inspect items below Models/Providers | Static `forEach` column exceeded viewport | Replace destination column with `LazyColumn` | Done | Bottom drawer XML showed Providers through Settings and Settings was tappable |
| UX-002 | P2 | Onboarding lacked an identity motif and setup sequence | Fresh install; inspect first screen | Functional copy only, no three-step framing | Add label, purpose copy and compact start sequence | Done | Fresh remediated XML showed identity and three steps |
| UX-003 | P2 | Compose colors were not centralized | Inspect theme across screens | Compose used default Material 3 theme; XML used separate dark colors | Add `MordecaiTheme` centralized dark ColorScheme | Done | APK compile/unit test passed |
| UX-004 | P1 | Onboarding may require too much scrolling with no persistent action context | Fresh install on 320x640 | Long mode cards fill viewport | Preserve vertical scroll; keep Continue near end | Needs verification | Continue remained at bottom XML |
| UX-005 | P1 | Provider configuration and model test are not in onboarding | Fresh install; continue to Chat | Setup guidance defers provider setup to later screens | Add a later guided provider/model/test step and link from onboarding | Open | Not implemented |
| UX-006 | P2 | No inline first-task prompt after setup | Complete onboarding; open workspace | No contextual first-action card | Add one-click first chat/task action | Open | Not implemented |
| UX-007 | P2 | Generic repeated navigation icons | Open drawer | App destinations reused generic build/memory icons | Define destination-specific iconography | Open | Static |
| UX-008 | P2 | Chat history does not prove process-survival persistence | Relaunch app after chat | In-memory Compose state | Verify/add persisted chat/session contract | Open | Backend records conversation but shell process state was not persisted in this pass |
| UX-009 | P2 | Keyboard may reduce chat viewport | Open chat and focus input | IME layout behavior | Run and tune `imePadding` / window insets | Needs verification | Chat result was observable after keyboard dismissal |
| UX-010 | P2 | No dedicated screen-reader/font-scale evidence | Enable TalkBack/font scale | Emulator/instrumentation not available in this pass | Run TalkBack and font-scale instrumentation | Blocked | Not claimed |
