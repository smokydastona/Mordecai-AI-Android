"""Tests for mordecai_core.provider_discovery.

All tests use a deterministic mock HTTP client and require no network.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from mordecai_core.provider_discovery import (
    DEFAULT_DISCOVERED_CATEGORY,
    DiscoveryCache,
    DiscoveryConflict,
    DiscoveryResult,
    DiscoverySource,
    GitHubReadmeAdapter,
    ProviderDiscoveryEngine,
    _default_fetch,
    _detect_protocol,
    _looks_free,
    _parse_readme_providers,
)


class FakeHttp:
    """Deterministic HTTP client: URL -> (status, headers, body) or exception."""

    def __init__(self, responses: dict[str, tuple[int, dict[str, str], str]]) -> None:
        self.responses = responses
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        timeout_seconds: float = 20.0,
    ):
        self.calls.append({"url": url, "headers": headers or {}})
        if url not in self.responses:
            raise RuntimeError(f"no mock response for {url}")
        return self.responses[url]


README_MARKDOWN = """# Free AI APIs

## Groq
Fast inference. https://api.groq.com/openai/v1/chat/completions
OpenAI-compatible. No API key required for anonymous tier.
60 requests per minute.

## Claude Proxy
Anthropic Claude endpoint. https://api.anthropic.com/v1/messages
Requires an API key.
"""


def test_detect_protocol_and_looks_free():
    assert _detect_protocol("OpenAI-compatible chat completions") == "openai"
    assert _detect_protocol("Anthropic Claude messages") == "anthropic"
    assert _detect_protocol("something custom") == "custom"
    assert _looks_free("This is a free tier with no payment") is True
    assert _looks_free("paid subscription required") is False


def test_parse_readme_producers_provenance():
    providers = _parse_readme_providers(README_MARKDOWN, "https://raw.githubusercontent.com/x/y/main/README.md", "src1")
    # Three sections: the document heading plus two provider headings.
    assert len(providers) == 3
    ids = {p.provider_id for p in providers}
    assert "groq" in ids
    assert "claude-proxy" in ids
    groq = next(p for p in providers if p.provider_id == "groq")
    assert groq.api_base_url == "https://api.groq.com/openai/v1/chat/completions"
    assert groq.api_protocol == "openai"
    assert groq.category == DEFAULT_DISCOVERED_CATEGORY  # unverified discovery is conservative
    assert any(f.field == "provider_discovery" for f in groq.provenance)
    assert all(f.source_id == "src1" for f in groq.provenance)
    assert all(f.confidence == "community-reported" for f in groq.provenance)


def test_adapter_isolates_failed_source():
    responses = {
        "https://api.github.com/repos/good/repo": (200, {}, '{"default_branch":"main"}'),
        "https://raw.githubusercontent.com/good/repo/main/README.md": (200, {}, README_MARKDOWN),
        "https://api.github.com/repos/bad/repo": (500, {}, "error"),
        "https://raw.githubusercontent.com/bad/repo/main/README.md": (404, {}, "not found"),
        "https://raw.githubusercontent.com/bad/repo/master/README.md": (404, {}, "not found"),
    }
    http = FakeHttp(responses)
    good = DiscoverySource(source_id="good", name="Good", url="https://github.com/good/repo")
    bad = DiscoverySource(source_id="bad", name="Bad", url="https://github.com/bad/repo")
    adapter = GitHubReadmeAdapter([good, bad])

    good_result = adapter.fetch(good, http)
    bad_result = adapter.fetch(bad, http)

    assert good_result.status == "ok"
    assert len(good_result.providers) == 3
    assert bad_result.status == "failed"
    assert bad_result.error is not None
    # Bad source failure did not raise and did not affect good source.


def test_engine_run_once_marks_unverified_and_nonroutable():
    responses = {
        "https://api.github.com/repos/good/repo": (200, {}, '{"default_branch":"main"}'),
        "https://raw.githubusercontent.com/good/repo/main/README.md": (200, {}, README_MARKDOWN),
    }
    http = FakeHttp(responses)
    good = DiscoverySource(source_id="good", name="Good", url="https://github.com/good/repo")
    adapter = GitHubReadmeAdapter([good])

    from mordecai_core.provider_registry import ProviderRegistry
    import tempfile, os
    tmp = tempfile.mkdtemp()
    registry = ProviderRegistry(tmp)
    engine = ProviderDiscoveryEngine(registry, [adapter], http=http)
    summary = engine.run_once([good])

    assert summary["source_count"] == 1
    assert summary["results"][0]["status"] == "ok"
    assert summary["results"][0]["provider_count"] == 3
    assert summary["failed_sources"] == []

    for pid in summary and []:
        pass
    for p in registry.list_providers():
        assert p.verification_status == "unverified"
        assert p.auto_routable is False
        assert p.category == DEFAULT_DISCOVERED_CATEGORY
        assert p.enabled is True


def test_failed_source_does_not_block_others():
    responses = {
        "https://api.github.com/repos/good/repo": (200, {}, '{"default_branch":"main"}'),
        "https://raw.githubusercontent.com/good/repo/main/README.md": (200, {}, README_MARKDOWN),
        "https://api.github.com/repos/bad/repo": (500, {}, "boom"),
        "https://raw.githubusercontent.com/bad/repo/main/README.md": (404, {}, "not found"),
        "https://raw.githubusercontent.com/bad/repo/master/README.md": (404, {}, "not found"),
    }
    http = FakeHttp(responses)
    good = DiscoverySource(source_id="good", name="Good", url="https://github.com/good/repo")
    bad = DiscoverySource(source_id="bad", name="Bad", url="https://github.com/bad/repo")
    adapter = GitHubReadmeAdapter([good, bad])

    from mordecai_core.provider_registry import ProviderRegistry
    import tempfile
    registry = ProviderRegistry(tempfile.mkdtemp())
    engine = ProviderDiscoveryEngine(registry, [adapter], http=http)
    summary = engine.run_once([good, bad])

    statuses = {r["source_id"]: r["status"] for r in summary["results"]}
    assert statuses == {"good": "ok", "bad": "failed"}
    assert summary["failed_sources"] == ["bad"]
    assert len(registry.list_providers()) == 3  # only good source's providers


def test_cache_conditional_headers_and_304():
    import tempfile
    cache = DiscoveryCache(tempfile.mkdtemp())
    url = "https://example.com/x"
    cache.write(url, body="body", etag="etag1", last_modified="lm1", status=200)
    headers = cache.conditional_headers(url)
    assert headers["If-None-Match"] == "etag1"
    assert headers["If-Modified-Since"] == "lm1"

    # Engine converts a 304 into an ok result with no providers.
    responses = {url: (304, {"ETag": "etag1"}, "")}
    http = FakeHttp(responses)
    source = DiscoverySource(source_id="s", name="s", url=url)
    adapter = GitHubReadmeAdapter([source])
    # GitHubReadmeAdapter expects a github URL; use it but force the readme URL.
    from unittest.mock import patch
    with patch.object(adapter, "_resolve_readme_url", return_value=(url, None)):
        result = adapter.fetch(source, http)
    assert result.status == "ok"
    assert result.providers == []


def test_conflict_detection_on_merge():
    from mordecai_core.provider_registry import ProviderRegistry
    import tempfile

    registry = ProviderRegistry(tempfile.mkdtemp())
    engine = ProviderDiscoveryEngine(registry, [], http=_default_fetch)

    from mordecai_core.provider_discovery import DiscoveredProvider, ProvenanceFact, DiscoveredModel

    first = DiscoveredProvider(
        provider_id="acme", name="Acme", api_base_url="https://api.acme.com/v1",
        api_protocol="openai", provenance=[
            ProvenanceFact(field="api_base_url", fact="a", source_url="s1", source_id="s1", retrieved_at="t1")
        ],
    )
    second = DiscoveredProvider(
        provider_id="acme", name="Acme", api_base_url="https://api.acme2.com/v2",
        api_protocol="anthropic", provenance=[
            ProvenanceFact(field="api_base_url", fact="b", source_url="s2", source_id="s2", retrieved_at="t2")
        ],
    )

    engine.merge_result(DiscoveryResult(source_id="s1", status="ok", providers=[first]))
    engine.merge_result(DiscoveryResult(source_id="s2", status="ok", providers=[second]))

    conflicts = { (c.provider_id, c.field) for c in engine.conflicts }
    assert ("acme", "api_base_url") in conflicts
    assert ("acme", "api_protocol") in conflicts


def test_default_fetch_is_importable():
    assert callable(_default_fetch)
