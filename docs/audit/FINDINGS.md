# Master Findings

| ID | Severity | Status | Title | DoD |
|---|---|---|---|---|
| F-001 | CRITICAL | CONFIRMED | Namespace isolation can silently downgrade | Required isolation cannot execute without an enforced backend |
| F-002 | CRITICAL | CONFIRMED | Remote worker authentication and pairing absent | Only approved authenticated workers can mutate tasks |
| F-003 | HIGH | CONFIRMED | Snapshot rollback is mutable and hash-unverified | Original state remains immutable and rollback rejects drift |
| F-004 | CRITICAL | CONFIRMED | MCP schema and dispatch are generic | Every tool has an individual server-validated contract |
| F-005 | HIGH | CONFIRMED | Windows verification subprocess behavior fails CI | Windows exact test passes with real evidence |
| F-006 | HIGH | CONFIRMED | Specialist roles are not independent agents | Role identities and evidence are structurally enforced |
| F-007 | MEDIUM | CONFIRMED | Task deadlines reset across run calls | One persistent absolute deadline survives pause/restart |
| F-008 | MEDIUM | CONFIRMED | Corruption health is not durable | Quarantine records survive repeated restart |
| F-009 | HIGH | CONFIRMED | Android toolchain operations are not a complete profile | APK/device/runtime verification only reported with evidence |
| F-010 | MEDIUM | CONFIRMED | Provider/tool contracts remain fragmented | One canonical contract drives API/MCP/runtime behavior |
| F-011 | MEDIUM | CONFIRMED | Repository index refresh is incomplete | Edit/add/delete/restart invalidation is tested |
| F-012 | HIGH | CONFIRMED | Remote MCP tools remain blocked | No mock or simulated worker is presented as operational |
