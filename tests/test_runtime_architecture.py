import asyncio
from types import SimpleNamespace

from mordecai.conversation import ConversationSessionManager
from mordecai.model_gateway import ModelCapability, ModelGateway
from mordecai.orchestrator import AgentOrchestrator
from mordecai.store import StateStore


def test_shared_session_uses_existing_store(tmp_path):
    store = StateStore(tmp_path, 100)
    session = ConversationSessionManager(store)
    session.append("user", "hello")
    assert [(entry.role, entry.content) for entry in session.history()] == [("user", "hello")]
    assert store.read_conversation()[0].content == "hello"


def test_engineering_task_registry_is_lazily_available(tmp_path):
    from mordecai.engineering import TaskRegistry, init_task_registry

    assert isinstance(init_task_registry(tmp_path), TaskRegistry)


def test_gateway_reports_actual_capabilities_and_delegates():
    class Router:
        def capabilities(self):
            return {"test": {"streaming": False, "vision": False,
                             "tool_calling": False, "max_context": 512, "local": True}}

        async def generate(self, system_prompt, message, context):
            return (system_prompt, message, context)

    gateway = ModelGateway(Router())
    assert gateway.capabilities() == [ModelCapability("test", False, False, False, 512, True)]
    assert asyncio.run(gateway.generate("system", "hello", "context")) == ("system", "hello", "context")


def test_orchestrator_persists_chat_and_delegates_model(tmp_path):
    session = ConversationSessionManager(StateStore(tmp_path, 100))

    class Gateway:
        async def generate(self, system_prompt, message, context):
            assert (system_prompt, message, context) == ("system", "hello", "context")
            return SimpleNamespace(content="reply", provider="test")

    runtime = SimpleNamespace(sessions=session, model_gateway=Gateway(), system_prompt="system",
                              _remember_from_message=lambda message: None,
                              _build_context=lambda message, session_id=None: "context")
    response = asyncio.run(AgentOrchestrator(runtime).chat("hello"))
    assert (response.reply, response.provider, response.memory_count) == ("reply", "test", 2)
    assert [entry.role for entry in session.history()] == ["user", "assistant"]