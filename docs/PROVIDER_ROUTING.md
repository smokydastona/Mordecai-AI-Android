# Provider Routing

**Status:** implemented and verified offline (Python test suite). Live provider access is optional and user-authorized only.

## Overview

Provider routing selects the best available model for each task and fails over when a provider becomes unavailable. It is implemented in `mordecai_core/intelligent_router.py` (task-aware selection) and `mordecai_core/quota_manager.py` (quota/rate-limit tracking and failover).

## Strict free-only enforcement

A centralized policy gate (`mordecai_core/provider_policy.py`, `PolicyGate`) executes before every external inference request and verifies:

1. Provider eligibility (enabled, free-eligible category).
2. Model eligibility (independent from provider eligibility).
3. Current account configuration (credentials present if account required).
4. Free quota availability (remaining quota > 0).
5. Billing requirements (no card-required, trial, or paid providers).
6. User permissions.
7. Endpoint security (validated URL).
8. Request cost classification.

If any required information is unknown, automatic routing is rejected. Paid, trial-only, and card-required providers cannot enter automatic routing. Failover never selects a paid or unknown provider. Paid fallback is impossible even when all free providers fail.

A provider is eligible for automatic routing only when all of the following hold:
* enabled,
* category is free-eligible (never card-required, trial/promotional, or paid),
* `verification_status == "verified"`,
* `auto_routable` is explicitly `true`.

## Task-aware selection

Supported task categories:

* General conversation
* Coding
* Repository exploration
* Architecture
* Planning
* Code generation
* Bug fixing
* Refactoring
* Test generation
* Code review
* Security analysis
* Documentation
* Long-context reasoning
* Vision
* Embeddings
* Tool execution

Models are scored using free-tier eligibility, verified availability, task-specific coding benchmark score, context capacity, tool-calling capability, structured-output capability, remaining quota, current health, latency, user preferences, and local hardware suitability.

## Failover

Automatic failover handles rate limiting, temporary provider failures, model unavailability, service outages, exhausted quotas, context limitations, and unsupported capabilities. Bounded exponential backoff with jitter is used. Authentication failures are not retried indefinitely. Conversation context is preserved when switching providers; tool calls and partial responses are not accidentally executed twice. Routing decisions are recorded for troubleshooting.

Users may select a fixed provider/model or enable automatic selection.

## Quota and rate-limit management

The `QuotaManager` / `FailoverManager` persistently tracks:

* Requests per minute, tokens per minute
* Requests per day, tokens per day
* Monthly limits
* Remaining allowance
* Reset timestamps
* Last request / last successful request
* Rate-limit events
* Estimated vs. measured usage (distinguished)
* Provider-reported usage (used when available)

HTTP 429 and `Retry-After` are honored. Daily and monthly reset times are respected. When a quota is exhausted, the affected model is marked unavailable until the appropriate reset or successful re-verification. Never invents a quota or remaining allowance.

## Tests

* `tests/test_intelligent_router.py` — task-aware routing with a synthetic registry.
* `tests/test_quota_manager.py` — quota tracking and failover decisions.
* `tests/test_provider_policy.py` — free-only guarantees (paid/trial/card/unverified blocked).
* `tests/test_provider_router.py` — legacy `ProviderRouter` behavior.
