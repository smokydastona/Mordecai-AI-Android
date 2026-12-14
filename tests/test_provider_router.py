import asyncio

from mordecai.config import Settings
from mordecai.policy import PolicyEngine
from mordecai.providers import ProviderRouter
from mordecai.proxy import SafeHttpClient
from mordecai.store import StateStore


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