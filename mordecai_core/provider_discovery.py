"""Free AI provider discovery and metadata ingestion.

This module implements a source-adapter system that retrieves provider and model
information from community-maintained directories (e.g. GitHub "awesome" lists).

Design principles:
* Discovery is discovery, not authorization. Every discovered provider enters the
  registry with ``verification_status = "unverified"`` and ``auto_routable = False``.
  It cannot be selected by automatic routing until the verification engine
  (Phase 5) confirms it works and its free tier is genuine.
* Community directories are treated as hints, not authoritative guarantees. No
  provider configuration is blindly imported.
* No scripts or executable content from discovered repositories are ever executed.
* Every discovered fact carries provenance (source URL, source id, retrieved-at
  timestamp, field) so conflicting claims can be traced and resolved.
* A failed discovery source never blocks other sources.
* Fetching is cached, incremental (ETag / Last-Modified), retried with bounded
  backoff, and rate-limit compliant.

The discovery engine depends only on an injected HTTP fetch callable and the
standard library, so it is portable across Mordecai Android, mordecai-plugin,
Mordecai Cloud, and Hive nodes. A concrete adapter backed by SafeHttpClient is
provided by the host application.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Protocol
from urllib.parse import urlparse

DEFAULT_GITHUB_BRANCHES = ("main", "master")

# Providers discovered from community directories are conservative: they are
# treated as paid/ineligible unless the source explicitly documents a free tier.
DEFAULT_DISCOVERED_CATEGORY = "paid"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return slug or "unknown"


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ProvenanceFact:
    """A single discovered fact with full source provenance."""

    field: str  # registry field this fact supports (e.g. "api_base_url")
    fact: str  # human-readable description of what was discovered
    source_url: str
    source_id: str
    retrieved_at: str
    confidence: str = "community-reported"  # community-reported | verified | estimate

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DiscoverySource:
    source_id: str
    name: str
    url: str  # repository or file URL
    kind: str = "github-readme"  # github-readme | github-api | custom-file
    enabled: bool = True
    last_retrieved: str | None = None
    last_status: str = "pending"  # pending | ok | failed | skipped
    last_error: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    fetch_count: int = 0
    failure_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DiscoveredModel:
    model_id: str
    name: str | None = None
    context_window: int | None = None
    capabilities: list[str] = field(default_factory=list)
    free_tier_eligible: bool | None = None  # None => not documented
    rate_limit_claims: dict[str, Any] = field(default_factory=dict)
    known_limitations: list[str] = field(default_factory=list)
    provenance: list[ProvenanceFact] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DiscoveredProvider:
    """Raw, unverified provider metadata produced by a discovery adapter."""

    provider_id: str
    name: str
    category: str = DEFAULT_DISCOVERED_CATEGORY
    api_base_url: str | None = None
    api_protocol: str = "custom"
    auth_requirements: list[str] = field(default_factory=list)
    models: list[DiscoveredModel] = field(default_factory=list)
    free_tier_claims: list[str] = field(default_factory=list)
    rate_limit_claims: dict[str, Any] = field(default_factory=dict)
    known_limitations: list[str] = field(default_factory=list)
    terms_of_service_url: str | None = None
    privacy_policy_url: str | None = None
    geographic_restrictions: list[str] = field(default_factory=list)
    provenance: list[ProvenanceFact] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DiscoveryConflict:
    """Conflicting claims about the same provider from different sources."""

    provider_id: str
    field: str
    values: list[dict[str, Any]]  # {source_id, value, source_url, retrieved_at}
    resolution: str = "unresolved"  # unresolved | manual-review | source-preferred


@dataclass(frozen=True)
class DiscoveryResult:
    source_id: str
    status: str  # ok | failed | skipped
    providers: list[DiscoveredProvider] = field(default_factory=list)
    error: str | None = None
    retrieved_at: str | None = None
    source_url: str | None = None
    etag: str | None = None
    last_modified: str | None = None


# ---------------------------------------------------------------------------
# HTTP fetch (injectable)
# ---------------------------------------------------------------------------


class HttpFetch(Protocol):
    def __call__(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        timeout_seconds: float = 20.0,
    ) -> tuple[int, dict[str, str], str]:
        """Return (status_code, response_headers, body_text)."""


def _default_fetch(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_seconds: float = 20.0,
) -> tuple[int, dict[str, str], str]:
    """Stdlib HTTP fetch with a browser-like UA and no redirects to unsafe schemes.

    Intended for discovery only; host applications may inject a policy-aware
    client (e.g. SafeHttpClient) instead.
    """
    import urllib.request
    import urllib.error

    req = urllib.request.Request(url, headers={"User-Agent": "Mordecai Discovery/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
            body = response.read().decode("utf-8", errors="replace")
            return response.status, dict(response.headers) or {}, body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return exc.code, dict(exc.headers) or {}, body
    except urllib.error.URLError as exc:
        raise RuntimeError(f"fetch failed for {url}: {exc}") from exc


# ---------------------------------------------------------------------------
# Caching (keyed by URL)
# ---------------------------------------------------------------------------


class DiscoveryCache:
    """File-backed cache of fetched discovery content.

    Entries are keyed by a hash of the fetched URL and store the body plus the
    ETag / Last-Modified values so conditional re-fetches avoid re-transferring
    unchanged content.
    """

    def __init__(self, cache_dir: str | Path) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:32]
        return self.cache_dir / f"{digest}.json"

    def read(self, url: str) -> dict[str, Any] | None:
        with self._lock:
            path = self._path(url)
            if not path.exists():
                return None
            try:
                with path.open("r", encoding="utf-8") as handle:
                    return json.load(handle)
            except (OSError, ValueError):
                return None

    def write(
        self,
        url: str,
        *,
        body: str,
        etag: str | None = None,
        last_modified: str | None = None,
        status: int,
    ) -> None:
        with self._lock:
            entry = {
                "url": url,
                "body": body,
                "etag": etag,
                "last_modified": last_modified,
                "status": status,
                "cached_at": _now(),
            }
            path = self._path(url)
            tmp = path.with_name(path.name + ".tmp")
            with tmp.open("w", encoding="utf-8") as handle:
                json.dump(entry, handle, indent=2)
            os.replace(tmp, path)

    def conditional_headers(self, url: str) -> dict[str, str]:
        with self._lock:
            entry = self.read(url)
            if not entry:
                return {}
            headers: dict[str, str] = {}
            if entry.get("etag"):
                headers["If-None-Match"] = str(entry["etag"])
            if entry.get("last_modified"):
                headers["If-Modified-Since"] = str(entry["last_modified"])
            return headers


# ---------------------------------------------------------------------------
# Source adapters
# ---------------------------------------------------------------------------


class DiscoverySourceAdapter(Protocol):
    """Adapter that discovers providers from a single source."""

    def fetch(
        self,
        source: DiscoverySource,
        http: HttpFetch,
        *,
        headers: dict[str, str] | None = None,
    ) -> DiscoveryResult:
        ...


def _parse_github_repo_url(url: str) -> tuple[str, str] | None:
    """Parse ``https://github.com/{owner}/{repo}`` into (owner, repo)."""
    parsed = urlparse(url)
    if parsed.hostname not in ("github.com", "www.github.com"):
        return None
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        return None
    return parts[0], parts[1].rstrip(".git")


def _default_readme_url(owner: str, repo: str, branch: str) -> str:
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/README.md"


def _github_api_url(owner: str, repo: str, path: str = "") -> str:
    return f"https://api.github.com/repos/{owner}/{repo}/{'contents/' + path if path else ''}"


_URL_RE = re.compile(r"https?://[^\s<>\\)`\"]+", re.IGNORECASE)
_RATE_RE = re.compile(
    r"(\d+)\s*(requests?|reqs?)\s*(per|/)\s*(minute|min|mo)\b",
    re.IGNORECASE,
)
_TOKEN_RATE_RE = re.compile(
    r"(\d+)\s*(tokens?|tpm)\s*(per|/)\s*(minute|min)\b", re.IGNORECASE
)


def _extract_urls(text: str) -> list[str]:
    return sorted(set(_URL_RE.findall(text)))


def _looks_free(text: str) -> bool:
    lowered = text.lower()
    free_markers = ("free", "no cost", "no payment", "no credit card", "no api key",
                    "open access", "tier")
    paid_markers = ("paid", "subscription", "billing", "credit card required",
                    "upgrade", "pay as you go")
    has_free = any(m in lowered for m in free_markers)
    has_paid = any(m in lowered for m in paid_markers)
    return has_free and not has_paid


def _detect_protocol(text: str) -> str:
    lowered = text.lower()
    if "anthropic" in lowered and "claude" in lowered:
        return "anthropic"
    if "openai" in lowered or "chat/completions" in lowered or "completions" in lowered:
        return "openai"
    return "custom"


def _parse_readme_providers(markdown: str, source_url: str, source_id: str) -> list[DiscoveredProvider]:
    """Heuristically parse provider candidates from a GitHub README.

    This is intentionally conservative: headings suggest provider names, URLs
    suggest endpoints, and keywords suggest protocol / auth / free tier. Nothing
    here is treated as verified.
    """
    retrieved_at = _now()
    providers: list[DiscoveredProvider] = []
    seen_ids: set[str] = set()

    # Split into heading-based sections.
    lines = markdown.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_heading = "document"
    current_lines: list[str] = []
    for line in lines:
        if re.match(r"^#{1,3}\s+\S", line):
            if current_lines:
                sections.append((current_heading, current_lines))
            current_heading = re.sub(r"^#{1,3}\s+", "", line).strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines:
        sections.append((current_heading, current_lines))

    for heading, section_lines in sections:
        section_text = "\n".join(section_lines)
        candidate_name = heading or "unknown provider"
        if len(candidate_name) > 120:
            candidate_name = candidate_name[:120]
        provider_id = _slug(candidate_name)
        if provider_id in seen_ids:
            provider_id = f"{provider_id}-{len(seen_ids)}"
        seen_ids.add(provider_id)

        urls = _extract_urls(section_text)
        api_base_url: str | None = None
        for url in urls:
            host = urlparse(url).hostname or ""
            if host in ("github.com", "raw.githubusercontent.com"):
                continue
            api_base_url = url
            break

        protocol = _detect_protocol(section_text)
        auth_requirements: list[str] = []
        lowered = section_text.lower()
        if "no api key" in lowered or "no key" in lowered or "anonymous" in lowered:
            auth_requirements.append("none")
        elif "api key" in lowered or "token" in lowered:
            auth_requirements.append("api-key")
        else:
            auth_requirements.append("unknown")

        rate_claims: dict[str, Any] = {}
        rm = _RATE_RE.search(section_text)
        if rm:
            rate_claims["requests_per_period"] = int(rm.group(1))
            rate_claims["period"] = rm.group(4)
        tm = _TOKEN_RATE_RE.search(section_text)
        if tm:
            rate_claims["tokens_per_period"] = int(tm.group(1))
            rate_claims["period"] = tm.group(4)

        free_claims: list[str] = []
        if _looks_free(section_text):
            free_claims.append("source documents a free tier (unverified)")

        model_urls = [u for u in urls if u != api_base_url]
        models = [
            DiscoveredModel(
                model_id=_slug(u),
                name=u,
                provenance=[
                    ProvenanceFact(
                        field="model_endpoint",
                        fact=f"Documented model/endpoint URL: {u}",
                        source_url=source_url,
                        source_id=source_id,
                        retrieved_at=retrieved_at,
                    )
                ],
            )
            for u in model_urls[:5]
        ]

        providers.append(
            DiscoveredProvider(
                provider_id=provider_id,
                name=candidate_name,
                category=DEFAULT_DISCOVERED_CATEGORY,
                api_base_url=api_base_url,
                api_protocol=protocol,
                auth_requirements=auth_requirements,
                models=models,
                free_tier_claims=free_claims,
                rate_limit_claims=rate_claims,
                known_limitations=[
                    "Discovered from community directory; not verified",
                    "Parsed heuristically from README; fields may be incomplete",
                ],
                provenance=[
                    ProvenanceFact(
                        field="provider_discovery",
                        fact=f"Provider '{candidate_name}' discovered in source {source_id}",
                        source_url=source_url,
                        source_id=source_id,
                        retrieved_at=retrieved_at,
                    )
                ],
            )
        )
    return providers


class GitHubReadmeAdapter:
    """Discovers providers from the README of a GitHub repository."""

    def __init__(self, sources: list[DiscoverySource]) -> None:
        self._sources = {s.source_id: s for s in sources}

    def source(self, source_id: str) -> DiscoverySource | None:
        return self._sources.get(source_id)

    def _resolve_readme_url(
        self,
        source: DiscoverySource,
        http: HttpFetch,
    ) -> tuple[str, str | None]:
        """Resolve the default branch and return (readme_url, error)."""
        parsed = _parse_github_repo_url(source.url)
        if not parsed:
            return "", f"unsupported source URL: {source.url}"
        owner, repo = parsed

        branch = "main"
        try:
            meta_status, _meta_headers, meta_body = http(
                _github_api_url(owner, repo),
                headers={"Accept": "application/vnd.github+json"},
                timeout_seconds=20.0,
            )
            if meta_status == 200:
                try:
                    meta = json.loads(meta_body)
                    branch = str(meta.get("default_branch", "main"))
                except ValueError:
                    pass
        except Exception:  # noqa: BLE001 - fall back to main/master
            pass

        for candidate in (branch, "main", "master"):
            url = _default_readme_url(owner, repo, candidate)
            try:
                status_code, _headers, _body = http(url, timeout_seconds=20.0)
                if status_code == 200:
                    return url, None
            except Exception:  # noqa: BLE001 - try next branch
                continue
        return "", f"could not resolve a readable README for {owner}/{repo}"

    def fetch(
        self,
        source: DiscoverySource,
        http: HttpFetch,
        *,
        headers: dict[str, str] | None = None,
    ) -> DiscoveryResult:
        if not source.enabled:
            return DiscoveryResult(source_id=source.source_id, status="skipped")

        retrieved_at = _now()
        readme_url, error = self._resolve_readme_url(source, http)
        if error:
            return DiscoveryResult(
                source_id=source.source_id,
                status="failed",
                error=error,
                retrieved_at=retrieved_at,
                source_url=source.url,
            )

        try:
            status_code, resp_headers, body = http(
                readme_url,
                headers=headers or {},
                timeout_seconds=20.0,
            )
            etag = resp_headers.get("ETag")
            last_modified = resp_headers.get("Last-Modified")

            if status_code == 304:
                return DiscoveryResult(
                    source_id=source.source_id,
                    status="ok",
                    providers=[],
                    retrieved_at=retrieved_at,
                    source_url=readme_url,
                    etag=etag,
                    last_modified=last_modified,
                )

            if status_code != 200:
                return DiscoveryResult(
                    source_id=source.source_id,
                    status="failed",
                    error=f"README fetch returned HTTP {status_code}",
                    retrieved_at=retrieved_at,
                    source_url=readme_url,
                )

            providers = _parse_readme_providers(body, readme_url, source.source_id)
            return DiscoveryResult(
                source_id=source.source_id,
                status="ok",
                providers=providers,
                retrieved_at=retrieved_at,
                source_url=readme_url,
                etag=etag,
                last_modified=last_modified,
            )
        except Exception as exc:  # noqa: BLE001 - one source must not block others
            return DiscoveryResult(
                source_id=source.source_id,
                status="failed",
                error=f"{type(exc).__name__}: {exc}",
                retrieved_at=retrieved_at,
                source_url=readme_url,
            )


# ---------------------------------------------------------------------------
# Discovery engine
# ---------------------------------------------------------------------------


class ProviderDiscoveryEngine:
    """Coordinates discovery across sources, merges into the registry, and
    tracks provenance and conflicts.

    The engine is source-agnostic: adapters are plugged in by the host. Each
    source is fetched independently, so a failure in one source never prevents
    the others from updating.
    """

    def __init__(
        self,
        registry,
        adapters: list[DiscoverySourceAdapter],
        *,
        http: HttpFetch | None = None,
        cache: DiscoveryCache | None = None,
        cache_dir: str | Path | None = None,
        max_retries: int = 3,
        base_retry_delay_seconds: float = 2.0,
        min_host_interval_seconds: float = 1.0,
    ) -> None:
        self.registry = registry
        self.adapters = list(adapters)
        self._base_http = http or _default_fetch
        self.cache = cache or (DiscoveryCache(cache_dir) if cache_dir else None)
        self.max_retries = max_retries
        self.base_retry_delay_seconds = base_retry_delay_seconds
        self.min_host_interval_seconds = min_host_interval_seconds
        self._lock = threading.RLock()
        self._last_host_call: dict[str, float] = {}
        self.results: list[DiscoveryResult] = []
        self.conflicts: list[DiscoveryConflict] = []

    # ------------------------------------------------------------------
    # Fetching with cache, conditional requests, retries, rate spacing
    # ------------------------------------------------------------------

    def _host(self, url: str) -> str:
        return urlparse(url).hostname or ""

    def _throttle(self, url: str) -> None:
        host = self._host(url)
        with self._lock:
            now = time.monotonic()
            last = self._last_host_call.get(host, 0.0)
            elapsed = now - last
            if elapsed < self.min_host_interval_seconds:
                time.sleep(self.min_host_interval_seconds - elapsed)
            self._last_host_call[host] = time.monotonic()

    def http(self, url: str, *, headers: dict[str, str] | None = None, timeout_seconds: float = 20.0):
        """Fetch one URL with conditional headers, cache storage, and retries."""
        merged_headers: dict[str, str] = {}
        if self.cache is not None:
            merged_headers.update(self.cache.conditional_headers(url))
        if headers:
            merged_headers.update(headers)

        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                self._throttle(url)
                status_code, resp_headers, body = self._base_http(
                    url, headers=merged_headers, timeout_seconds=timeout_seconds
                )

                if self.cache is not None and status_code == 200:
                    self.cache.write(
                        url,
                        body=body,
                        etag=resp_headers.get("ETag"),
                        last_modified=resp_headers.get("Last-Modified"),
                        status=status_code,
                    )
                return status_code, resp_headers, body
            except Exception as exc:  # noqa: BLE001 - bounded retries then report
                last_exc = exc
                if attempt < self.max_retries - 1:
                    delay = self.base_retry_delay_seconds * (2 ** attempt)
                    time.sleep(delay)
        assert last_exc is not None
        raise last_exc

    # ------------------------------------------------------------------
    # Orchestration
    # ------------------------------------------------------------------

    def discover_source(
        self, adapter: DiscoverySourceAdapter, source: DiscoverySource
    ) -> DiscoveryResult:
        """Fetch and parse one source. Failures are isolated to this source."""
        if not source.enabled:
            return DiscoveryResult(source_id=source.source_id, status="skipped")

        headers: dict[str, str] = {}
        if self.cache is not None:
            # Conditional headers are computed per URL inside ``adapter.fetch``
            # via the engine's ``http`` wrapper; here we only mark retrieval.
            pass

        try:
            result = adapter.fetch(source, self.http)
        except Exception as exc:  # noqa: BLE001 - isolate source failures
            result = DiscoveryResult(
                source_id=source.source_id,
                status="failed",
                error=f"{type(exc).__name__}: {exc}",
                retrieved_at=_now(),
                source_url=source.url,
            )

        # Record retrieval metadata on the source.
        try:
            source_last = DiscoverySource(
                source_id=source.source_id,
                name=source.name,
                url=source.url,
                kind=source.kind,
                enabled=source.enabled,
                last_retrieved=_now(),
                last_status=result.status,
                last_error=result.error,
                etag=result.etag,
                last_modified=result.last_modified,
                fetch_count=source.fetch_count + 1,
                failure_count=source.failure_count + (1 if result.status == "failed" else 0),
            )
        except Exception:  # noqa: BLE001
            source_last = source

        return result

    def merge_result(
        self,
        result: DiscoveryResult,
        *,
        mark_unverified: bool = True,
    ) -> list[str]:
        """Merge a discovery result into the registry.

        Returns the list of provider IDs touched. Discovered providers are
        written as unverified and non-routable regardless of source claims.
        """
        touched: list[str] = []
        with self._lock:
            for provider in result.providers:
                existing = self.registry.get_provider(provider.provider_id)
                provenance = list(provider.provenance)
                if existing is not None:
                    provenance = list(existing.provenance) + provenance
                    self._record_conflicts(existing, provider, result.source_id, result.source_url or "")
                record = self._to_registry_record(provider, provenance, mark_unverified)
                self.registry.register_provider(record)
                touched.append(provider.provider_id)
        return touched

    def _to_registry_record(
        self,
        provider: DiscoveredProvider,
        provenance: list[ProvenanceFact | dict[str, Any]],
        mark_unverified: bool,
    ):
        from mordecai_core.provider_registry import (
            ModelRateLimit,
            ModelRecord,
            ProviderQuota,
            ProviderRecord,
        )

        def provenance_to_dict(item: ProvenanceFact | dict[str, Any]) -> dict[str, Any]:
            if hasattr(item, "to_dict"):
                return item.to_dict()  # type: ignore[no-any-return]
            return dict(item)

        provenance_dicts = [provenance_to_dict(item) for item in provenance]

        models = {}
        for m in provider.models:
            models[m.model_id] = ModelRecord(
                model_id=m.model_id,
                name=m.name or m.model_id,
                context_window=m.context_window,
                capabilities=list(m.capabilities),
                free_tier_eligible=bool(m.free_tier_eligible) if m.free_tier_eligible is not None else False,
                rate_limits=ModelRateLimit(**{
                    k: v for k, v in m.rate_limit_claims.items()
                    if k in ("requests_per_minute", "tokens_per_minute",
                             "requests_per_day", "tokens_per_day", "notes")
                }),
                known_limitations=list(m.known_limitations),
                verified=False,
                provenance=[f.to_dict() for f in m.provenance],
            )

        return ProviderRecord(
            provider_id=provider.provider_id,
            name=provider.name,
            category=provider.category,
            api_base_url=provider.api_base_url,
            api_protocol=provider.api_protocol,
            auth_requirements=list(provider.auth_requirements),
            models=models,
            streaming_support=False,
            tool_calling_support=False,
            vision_support=False,
            embedding_support=False,
            structured_output_support=False,
            free_tier_classification=provider.category,
            rate_limits=ModelRateLimit(**{
                k: v for k, v in provider.rate_limit_claims.items()
                if k in ("requests_per_minute", "tokens_per_minute",
                         "requests_per_day", "tokens_per_day", "notes")
            }),
            quota=None,
            geographic_restrictions=list(provider.geographic_restrictions),
            account_required="api-key" in provider.auth_requirements or "unknown" in provider.auth_requirements,
            card_required=False,
            terms_of_service_url=provider.terms_of_service_url,
            privacy_policy_url=provider.privacy_policy_url,
            last_verification_timestamp=None,
            verification_status="unverified" if mark_unverified else "pending",
            health_status="unknown",
            known_limitations=list(provider.known_limitations),
            enabled=True,
            auto_routable=False,
            provenance=provenance_dicts,
            discovered_at=_now(),
        )

    def _record_conflicts(
        self,
        existing,
        incoming: DiscoveredProvider,
        source_id: str,
        source_url: str,
    ) -> None:
        now = _now()
        checks = [
            ("api_base_url", existing.api_base_url, incoming.api_base_url),
            ("api_protocol", existing.api_protocol, incoming.api_protocol),
        ]
        for field, existing_value, incoming_value in checks:
            if existing_value is None and incoming_value is None:
                continue
            if existing_value == incoming_value:
                continue
            existing_prov = (existing.provenance[0] if existing.provenance else {})
            self.conflicts.append(
                DiscoveryConflict(
                    provider_id=existing.provider_id,
                    field=field,
                    values=[
                        {"source_id": "registry", "value": existing_value,
                         "source_url": existing_prov.get("source_url", ""),
                         "retrieved_at": existing_prov.get("retrieved_at", "")},
                        {"source_id": source_id, "value": incoming_value,
                         "source_url": source_url, "retrieved_at": now},
                    ],
                    resolution="unresolved",
                )
            )

    def run_once(
        self,
        sources: list[DiscoverySource],
        *,
        mark_unverified: bool = True,
    ) -> dict[str, Any]:
        """Run discovery across all enabled sources and merge results.

        Returns a summary dict with per-source results, conflicts, and counts.
        """
        run_results: list[DiscoveryResult] = []
        for adapter in self.adapters:
            for source in sources:
                if adapter.source(source.source_id) is None:
                    continue
                result = self.discover_source(adapter, source)
                run_results.append(result)
                self.merge_result(result, mark_unverified=mark_unverified)

        self.results = run_results
        return {
            "run_at": _now(),
            "source_count": len(sources),
            "enabled_count": sum(1 for s in sources if s.enabled),
            "results": [
                {
                    "source_id": r.source_id,
                    "status": r.status,
                    "provider_count": len(r.providers),
                    "error": r.error,
                    "retrieved_at": r.retrieved_at,
                    "source_url": r.source_url,
                }
                for r in run_results
            ],
            "conflicts": [c.to_dict() for c in self.conflicts],
            "total_providers_discovered": sum(len(r.providers) for r in run_results),
            "failed_sources": [r.source_id for r in run_results if r.status == "failed"],
        }
