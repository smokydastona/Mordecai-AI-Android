import asyncio
import json

import httpx
import pytest

from mordecai.config import Settings
from mordecai.policy import PolicyEngine
from mordecai.providers import ProviderRouter
from mordecai.proxy import SafeHttpClient
from mordecai.store import StateStore
from mordecai_core.provider_contracts import OllamaProvider, ProviderError, ProviderRequest, ProviderResult


class RecordingProxy(SafeHttpClient):
    def __init__(self, settings, policy, store):
        super().__init__(settings, policy, store)
        self.calls = []

    async def post_json(self, url, payload, headers=None):
        self.calls.append({"url": url, "payload": payload, "headers": headers or {}})
        return {"choices": [{"message": {"content": "proxied reply"}}]}


def test_provider_router_uses_proxy_for_openai_calls(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        openai_base_url="https://api.openai.com/v1",
        openai_api_key="secret",
        openai_model="gpt-test",
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    policy = PolicyEngine(settings)
    proxy = RecordingProxy(settings, policy, store)
    router = ProviderRouter(settings, proxy)

    reply = asyncio.run(router.generate("system", "hello", "context"))

    assert reply.provider == "openai-compatible"
    assert reply.content == "proxied reply"
    assert proxy.calls
    assert proxy.calls[0]["url"] == "https://api.openai.com/v1/chat/completions"


class FailingProxy(RecordingProxy):
    async def post_json(self, url, payload, headers=None):
        raise RuntimeError("upstream 503")


class MalformedProxy(RecordingProxy):
    async def post_json(self, url, payload, headers=None):
        return {"unexpected": "shape"}


def _router(tmp_path, proxy):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        openai_base_url="https://api.openai.com/v1",
        openai_api_key="secret",
        openai_model="gpt-test",
    )
    return ProviderRouter(settings, proxy)


def test_provider_router_sends_custom_headers_without_overriding_bearer(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        openai_base_url="https://api.openai.com/v1",
        openai_api_key="secret",
        openai_model="gpt-test",
        provider_custom_headers={"openai-compatible": {"X-Tenant": "mordecai", "Authorization": "Bearer attacker"}},
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    proxy = RecordingProxy(settings, PolicyEngine(settings), store)
    router = ProviderRouter(settings, proxy)

    asyncio.run(router.generate("system", "hello", "context"))

    assert proxy.calls[0]["headers"]["X-Tenant"] == "mordecai"
    assert proxy.calls[0]["headers"]["Authorization"] == "Bearer secret"


def test_provider_router_rotates_openai_keys(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        openai_base_url="https://api.openai.com/v1",
        openai_api_key="secret",
        openai_model="gpt-test",
        provider_keys={"openai-compatible": ["rot-a", "rot-b"]},
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    proxy = RecordingProxy(settings, PolicyEngine(settings), store)
    router = ProviderRouter(settings, proxy)

    asyncio.run(router.generate("system", "first", "context"))
    asyncio.run(router.generate("system", "second", "context"))

    assert proxy.calls[0]["headers"]["Authorization"] == "Bearer rot-a"
    assert proxy.calls[1]["headers"]["Authorization"] == "Bearer rot-b"


def test_remote_failure_falls_back_to_rule_based(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai",
        openai_base_url="https://api.openai.com/v1",
        openai_api_key="secret", openai_model="gpt-test")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    router = _router(tmp_path, FailingProxy(settings, PolicyEngine(settings), store))
    reply = asyncio.run(router.generate("system", "hello", "context"))
    assert reply.provider == "rule-based"
    outcomes = [(d["provider"], d["outcome"]) for d in router.recent_decisions()]
    assert ("openai-compatible", "failed_fallback") in outcomes
    assert ("rule-based", "fallback") in outcomes


def test_malformed_remote_response_falls_back_to_rule_based(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai",
        openai_base_url="https://api.openai.com/v1",
        openai_api_key="secret", openai_model="gpt-test")
    store = StateStore(settings.state_dir, settings.max_log_entries)
    router = _router(tmp_path, MalformedProxy(settings, PolicyEngine(settings), store))
    reply = asyncio.run(router.generate("system", "hello", "context"))
    assert reply.provider == "rule-based"
    failed = [d for d in router.recent_decisions() if d["outcome"] == "failed_fallback"]
    assert failed and "malformed-response" in (failed[0]["error"] or "")


def test_ollama_provider_sends_chat_to_loopback(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        provider_custom_headers={"ollama": {"X-Local-Client": "mordecai"}},
    )
    observed = {}

    def handle(request):
        observed["url"] = str(request.url)
        observed["headers"] = request.headers
        observed["payload"] = request.read().decode("utf-8")
        return httpx.Response(200, json={"message": {"content": "local reply"}})

    provider = OllamaProvider(
        settings,
        client_factory=lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(handle),
            trust_env=False,
        ),
    )
    reply = asyncio.run(provider.chat(ProviderRequest("system", "hello", "context")))

    assert reply == ProviderResult("ollama", "local reply")
    assert observed["url"] == "http://127.0.0.1:11434/api/chat"
    assert observed["headers"]["X-Local-Client"] == "mordecai"
    payload = json.loads(observed["payload"])
    assert payload["model"] == "llama3.1"
    assert payload["stream"] is False


def test_ollama_provider_bounds_response_body(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        max_response_bytes=16,
    )
    provider = OllamaProvider(
        settings,
        client_factory=lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json={"message": {"content": "response exceeds limit"}})
            ),
            trust_env=False,
        ),
    )

    with pytest.raises(ProviderError, match="response-too-large"):
        asyncio.run(provider.chat(ProviderRequest("system", "hello", "context")))


def test_ollama_provider_refuses_non_loopback_endpoints(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        ollama_base_url="http://192.168.1.20:11434",
        ollama_model="qwen",
    )
    provider = OllamaProvider(settings)

    with pytest.raises(ProviderError, match="loopback endpoint"):
        asyncio.run(provider.chat(ProviderRequest("system", "hello", "context")))


def test_ollama_provider_refuses_invalid_ports(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        ollama_base_url="http://127.0.0.1:not-a-port",
    )
    provider = OllamaProvider(settings)

    with pytest.raises(ProviderError, match="invalid port"):
        asyncio.run(provider.chat(ProviderRequest("system", "hello", "context")))


def test_selected_ollama_profile_uses_ollama_provider(tmp_path, monkeypatch):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        model_routing_preference="user-selected",
        selected_model_profile="ollama-local",
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    router = ProviderRouter(settings, RecordingProxy(settings, PolicyEngine(settings), store))

    async def fake_ollama_chat(self, request):
        assert request.message == "hello"
        return ProviderResult("ollama", "model reply")

    monkeypatch.setattr(OllamaProvider, "chat", fake_ollama_chat)
    reply = asyncio.run(router.generate("system", "hello", "context"))

    assert reply.provider == "ollama"
    assert reply.content == "model reply"
    assert router.recent_decisions()[0]["outcome"] == "selected"


def test_selected_unimplemented_local_profile_fails_instead_of_rule_fallback(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        model_routing_preference="user-selected",
        selected_model_profile="llama.cpp-qwen2.5-3b",
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    router = ProviderRouter(settings, RecordingProxy(settings, PolicyEngine(settings), store))

    with pytest.raises(ProviderError, match="no implemented chat adapter"):
        asyncio.run(router.generate("system", "hello", "context"))

    assert router.recent_decisions()[0]["outcome"] == "unavailable"


def test_selected_cloud_profile_fails_clearly_when_unconfigured(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        model_routing_preference="user-selected",
        selected_model_profile="mordecai-cloud",
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    router = ProviderRouter(settings, RecordingProxy(settings, PolicyEngine(settings), store))

    with pytest.raises(ProviderError, match="requires a base URL"):
        asyncio.run(router.generate("system", "hello", "context"))

    assert router.recent_decisions()[-1]["outcome"] == "failed"


def test_selected_ollama_failure_is_not_hidden_by_rule_fallback(tmp_path, monkeypatch):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        model_routing_preference="user-selected",
        selected_model_profile="ollama-local",
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    router = ProviderRouter(settings, RecordingProxy(settings, PolicyEngine(settings), store))

    async def fail_ollama_chat(self, request):
        raise ProviderError("request-failed", "Ollama unavailable")

    monkeypatch.setattr(OllamaProvider, "chat", fail_ollama_chat)
    with pytest.raises(ProviderError, match="Ollama unavailable"):
        asyncio.run(router.generate("system", "hello", "context"))

    assert router.recent_decisions()[-1]["outcome"] == "failed"