import asyncio
import json

import httpx
import pytest

from mordecai.config import Settings
from mordecai.policy import PolicyEngine
from mordecai.providers import ProviderRouter
from mordecai.proxy import SafeHttpClient
from mordecai.store import StateStore
from mordecai_core.provider_contracts import (
    LlamaCppProvider,
    OllamaProvider,
    ProviderError,
    ProviderRequest,
    ProviderResult,
)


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


class _FakeSubprocess:
    def __init__(self, stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0):
        self.stdout = asyncio.StreamReader()
        self.stdout.feed_data(stdout)
        self.stdout.feed_eof()
        self.stderr = asyncio.StreamReader()
        self.stderr.feed_data(stderr)
        self.stderr.feed_eof()
        self.returncode = returncode

    async def wait(self):
        return self.returncode

    def kill(self):
        self.returncode = -9


def test_llama_cpp_provider_runs_offline_single_turn_and_returns_bounded_output(tmp_path, monkeypatch):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        max_response_bytes=128,
        local_model_timeout_seconds=1,
        local_model_max_output_tokens=96,
    )
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    model_path = settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf"
    model_path.write_bytes(b"test-model")
    observed = {}

    monkeypatch.setenv("LLAMA_ARG_MODEL_URL", "https://example.invalid/model.gguf")
    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: "C:/tools/llama-cli.exe")

    async def fake_create_subprocess_exec(*args, **kwargs):
        observed["args"] = args
        observed["kwargs"] = kwargs
        return _FakeSubprocess(stdout=b" model response \n")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)
    provider = LlamaCppProvider(settings)

    reply = asyncio.run(provider.chat(ProviderRequest("system rules", "hello", "useful context")))

    assert reply == ProviderResult("llama.cpp", "model response")
    args = list(observed["args"])
    assert args[0].endswith("llama-cli.exe")
    assert args[1:3] == ["--offline", "--model"]
    assert str(model_path.resolve()) in args
    assert args[args.index("--system-prompt") + 1] == "system rules\n\nContext:\nuseful context"
    assert args[args.index("--prompt") + 1] == "hello"
    assert args[args.index("--predict") + 1] == "96"
    assert args.index("--conversation") < args.index("--single-turn")
    assert observed["kwargs"]["stdin"] == asyncio.subprocess.DEVNULL
    assert "shell" not in observed["kwargs"]
    assert observed["kwargs"]["cwd"] == str(settings.models_dir)
    assert "LLAMA_ARG_MODEL_URL" not in observed["kwargs"]["env"]
    assert "HF_TOKEN" not in observed["kwargs"]["env"]


def test_llama_cpp_provider_rejects_missing_binary_and_model_without_spawning(tmp_path, monkeypatch):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    provider = LlamaCppProvider(settings)
    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: None)

    with pytest.raises(ProviderError, match="llama-cli is not available"):
        asyncio.run(provider.chat(ProviderRequest("system", "hello", "context")))

    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: "llama-cli")
    with pytest.raises(ProviderError, match="local GGUF model is unavailable"):
        asyncio.run(provider.chat(ProviderRequest("system", "hello", "context")))


def test_llama_cpp_provider_bounds_stdout(tmp_path, monkeypatch):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        max_response_bytes=16,
    )
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    (settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf").write_bytes(b"test-model")
    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: "llama-cli")
    observed = {}

    async def fake_create_subprocess_exec(*args, **kwargs):
        observed["args"] = args
        observed["kwargs"] = kwargs
        return _FakeSubprocess(stdout=b"x" * 17)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    with pytest.raises(ProviderError, match="response-too-large"):
        asyncio.run(LlamaCppProvider(settings).chat(ProviderRequest("system", "hello", "context")))
    assert observed["kwargs"]["stdout"] == asyncio.subprocess.PIPE


def test_llama_cpp_provider_surfaces_cli_failure(tmp_path, monkeypatch):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    (settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf").write_bytes(b"test-model")
    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: "llama-cli")
    observed = {}

    async def fake_create_subprocess_exec(*args, **kwargs):
        observed["args"] = args
        observed["kwargs"] = kwargs
        return _FakeSubprocess(stderr=b"invalid GGUF", returncode=1)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    with pytest.raises(ProviderError, match="invalid GGUF"):
        asyncio.run(LlamaCppProvider(settings).chat(ProviderRequest("system", "hello", "context")))
    assert observed["kwargs"]["stderr"] == asyncio.subprocess.PIPE


def test_llama_cpp_provider_kills_process_on_timeout(tmp_path, monkeypatch):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        local_model_timeout_seconds=0.01,
    )
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    (settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf").write_bytes(b"test-model")
    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: "llama-cli")
    observed = {}

    async def fake_create_subprocess_exec(*args, **kwargs):
        process = _FakeSubprocess()
        process.returncode = None
        process.finished = asyncio.Event()

        async def wait_until_killed():
            await process.finished.wait()
            return process.returncode

        def kill_process():
            process.returncode = -9
            process.finished.set()

        process.wait = wait_until_killed
        process.kill = kill_process
        observed["process"] = process
        observed["args"] = args
        observed["kwargs"] = kwargs
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    with pytest.raises(ProviderError, match="timeout"):
        asyncio.run(LlamaCppProvider(settings).chat(ProviderRequest("system", "hello", "context")))

    assert observed["process"].returncode == -9
    assert observed["args"]
    assert observed["kwargs"]["stdin"] == asyncio.subprocess.DEVNULL


def test_llama_cpp_provider_kills_process_when_chat_is_cancelled(tmp_path, monkeypatch):
    settings = Settings(workspace_dir=tmp_path, state_dir=tmp_path / ".mordecai")
    settings.models_dir.mkdir(parents=True, exist_ok=True)
    (settings.models_dir / "Qwen2.5-3B-Instruct-Q4_K_M.gguf").write_bytes(b"test-model")
    monkeypatch.setattr("mordecai_core.provider_contracts.shutil.which", lambda _: "llama-cli")
    observed = {}

    async def fake_create_subprocess_exec(*args, **kwargs):
        process = _FakeSubprocess()
        process.returncode = None
        process.finished = asyncio.Event()

        async def wait_until_killed():
            await process.finished.wait()
            return process.returncode

        def kill_process():
            process.returncode = -9
            process.finished.set()

        process.wait = wait_until_killed
        process.kill = kill_process
        observed["process"] = process
        observed["args"] = args
        observed["kwargs"] = kwargs
        observed["started"].set()
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    async def cancel_chat():
        observed["started"] = asyncio.Event()
        task = asyncio.create_task(LlamaCppProvider(settings).chat(ProviderRequest("system", "hello", "context")))
        await observed["started"].wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(cancel_chat())
    assert observed["process"].returncode == -9
    assert observed["args"]
    assert observed["kwargs"]["stdin"] == asyncio.subprocess.DEVNULL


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


def test_selected_llama_cpp_profile_uses_llama_cpp_provider(tmp_path, monkeypatch):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        model_routing_preference="user-selected",
        selected_model_profile="llama.cpp-qwen2.5-3b",
    )
    store = StateStore(settings.state_dir, settings.max_log_entries)
    router = ProviderRouter(settings, RecordingProxy(settings, PolicyEngine(settings), store))

    async def fake_llama_chat(self, request):
        assert request.message == "hello"
        return ProviderResult("llama.cpp", "local llama response")

    monkeypatch.setattr(LlamaCppProvider, "chat", fake_llama_chat)
    reply = asyncio.run(router.generate("system", "hello", "context"))

    assert reply.provider == "llama.cpp"
    assert reply.content == "local llama response"
    assert router.recent_decisions()[0]["outcome"] == "selected"


def test_selected_unimplemented_local_profile_fails_instead_of_rule_fallback(tmp_path):
    settings = Settings(
        workspace_dir=tmp_path,
        state_dir=tmp_path / ".mordecai",
        model_routing_preference="user-selected",
        selected_model_profile="llamafile-gemma-3-1b",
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