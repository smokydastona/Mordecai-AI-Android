# Provider Discovery

**Status:** implemented and verified offline (Python test suite). Live provider access is optional and user-authorized only.

## Overview

Provider discovery is the mechanism by which Mordecai learns about available AI inference providers from community-maintained indexes and additional registered sources. Discovery is **discovery, not authorization**: every discovered provider enters the registry with `verification_status = "unverified"` and `auto_routable = False`. It cannot be selected by automatic routing until the verification engine confirms it works and its free tier is genuine.

Community repositories are discovery indexes, not proof of availability or free access.

## Default discovery sources

Four community sources are integrated and retained as defaults:

1. https://github.com/RitOnchain/awesome-free-ai-apis
2. https://github.com/OuterSpacee/free-ai-apis
3. https://github.com/cheahjs/free-llm-api-resources
4. https://github.com/mnfst/awesome-free-llm-apis

## Source-adapter system

Discovery uses a pluggable source-adapter system implemented in `mordecai_core/provider_discovery.py`. Key behaviors:

* **Fetches current repository contents** (raw README or structured files) over HTTPS.
* **Detects default branch changes** and re-resolves the correct ref.
* **Uses ETags and Last-Modified headers** for conditional, cache-friendly refresh.
* **Caches retrieved information** so repeated runs avoid re-fetching unchanged content.
* **Detects changed provider entries** — new, changed, and removed providers are reported per source.
* **Detects changed API endpoints**, new models, changed free-tier eligibility, changed authentication requirements, card requirements, and discontinued free tiers.
* **Detects conflicting information between sources** and records them as unresolved conflicts with full provenance (source URL, source id, retrieved-at timestamp, field).
* **Records retrieval timestamps and source provenance** so community-discovered metadata is never mistaken for verified ground truth.
* **Handles unavailable repositories** — a failed discovery source never blocks other sources.
* **Supports structured JSON, YAML, and Markdown** sources when appropriate; does not assume every repository uses the same format.
* **Never executes scripts, downloaded code, or installation instructions** from discovery repositories.
* **Treats all external content as untrusted data.**

## Registration of additional sources

Additional discovery sources can be registered through the provider registry without modifying application source code. Supported source types:

* GitHub repositories
* Official provider documentation
* Official provider model catalogs
* Official API documentation
* Official pricing and free-tier documentation
* Provider status pages

## Discovery run output

A discovery run returns a summary with per-source results (status, provider count, error, retrieved-at, source URL), detected conflicts, total providers discovered, and failed sources. Results are merged into the registry with `mark_unverified = True` so all discovered providers start ineligible for automatic routing.

## Security

All discovery fetching goes through validated HTTPS URLs. Retrieved content is treated as untrusted input and is not executed. No secrets are ever sent to discovery sources.

## Tests

`tests/test_provider_discovery.py` covers source parsing, caching, source failures, and source conflicts using deterministic mock transports — no network access.
