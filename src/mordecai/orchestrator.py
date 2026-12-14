from __future__ import annotations

from typing import TYPE_CHECKING

from mordecai.avatar import classify_avatar_emotion
from mordecai.models import ChatResponse
from mordecai.engineering.permissions import TaskPermissions

if TYPE_CHECKING:
    from mordecai.agent import MordecaiRuntime


class AgentOrchestrator:
    """Coordinate one chat turn using the runtime's established services."""

    def __init__(self, runtime: MordecaiRuntime) -> None:
        self.runtime = runtime

    async def chat(self, message: str, *, mode: str = "auto", session_id: str | None = None,
                   request_id: str | None = None, allow_writes: bool = False,
                   allow_commands: bool = False, allow_paid: bool = False) -> ChatResponse:
        runtime = self.runtime
        session_id = runtime.sessions.normalize_session_id(session_id)
        runtime.sessions.append("user", message, session_id=session_id)
        runtime._remember_from_message(message)
        actions: list[str] = []
        lowered = message.lower().strip()
        context = runtime._build_context(message)

        if lowered.startswith("override:"):
            reply = "Override acknowledged. Safety and physical-harm constraints remain in force."
            provider_name = "policy-engine"
            actions.append("override-acknowledged")
            response_mode = "conversation"
            status = "completed"
            task_id = None
            evidence: list[dict[str, object]] = []
        elif lowered.startswith("github search "):
            query = message[len("github search ") :].strip()
            results = await runtime.proxy.github_search_repositories(query, 5)
            reply = "\n".join(f"- {item['full_name']} ({item['stars']} stars): {item['url']}" for item in results) or "No repositories found."
            provider_name = "github-search"
            actions.append("github-search")
            response_mode = "research"
            status = "completed"
            task_id = None
            evidence = []
        elif lowered.startswith("fetch "):
            url = message[len("fetch ") :].strip()
            text = await runtime.proxy.fetch_text(url)
            reply = text[:2000]
            provider_name = "safe-proxy"
            actions.append("fetch-url")
            response_mode = "research"
            status = "completed"
            task_id = None
            evidence = []
        else:
            response_mode = await self._classify_mode(message, mode, context)
            coding_modes = {
                "coding", "debugging", "testing", "build", "documentation",
                "repository_analysis", "android_development", "linux_development",
                "system_diagnostics", "task_continuation",
            }
            if response_mode in coding_modes:
                requested_permissions = TaskPermissions(
                    allow_file_writes=allow_writes,
                    allow_commands=allow_commands,
                    allow_paid_models=allow_paid,
                )
                if allow_writes and not runtime.settings.enable_coding_writes:
                    reply = "Coding task denied: file writes require MORDECAI_ENABLE_CODING_WRITES=true."
                    provider_name = "policy-engine"
                    actions = ["coding-request-denied"]
                    status = "blocked"
                    evidence = [{"check_name": "write_permission", "status": "FAILED", "details": {"reason": "explicit write permission not enabled"}}]
                    task_id = None
                elif allow_paid and not runtime.settings.enable_coding_paid_models:
                    reply = "Coding task denied: paid models require MORDECAI_ENABLE_CODING_PAID_MODELS=true."
                    provider_name = "policy-engine"
                    actions = ["coding-paid-model-denied"]
                    status = "blocked"
                    evidence = [{"check_name": "paid_model_permission", "status": "FAILED", "details": {"reason": "global paid-model permission not enabled"}}]
                    task_id = None
                elif allow_commands and not runtime.settings.enable_coding_commands:
                    reply = "Coding task denied: commands require MORDECAI_ENABLE_CODING_COMMANDS=true."
                    provider_name = "policy-engine"
                    actions = ["coding-command-denied"]
                    status = "blocked"
                    evidence = [{"check_name": "command_permission", "status": "FAILED", "details": {"reason": "global command permission not enabled"}}]
                    task_id = None
                else:
                    goal = message[len("/engineering "):].strip() if lowered.startswith("/engineering ") else message
                    repair_mode = response_mode == "debugging"
                    task_id = runtime.engineering.create_task(
                        goal,
                        repair_mode=repair_mode,
                        idempotency_key=request_id,
                        permissions=requested_permissions,
                    )
                    result = await runtime.engineering.run_task(task_id, allow_paid=allow_paid)
                    status = str(result.get("status", "failed"))
                    provider_name = "engineering-agent"
                    actions = ["engineering-task", f"task:{task_id}"]
                    evidence = runtime.engineering.get_task(task_id).to_dict().get("steps", [])
                    reply = self._format_engineering_reply(result)
            else:
                provider_reply = await runtime.model_gateway.generate(runtime.system_prompt, message, context)
                reply = provider_reply.content
                provider_name = provider_reply.provider
                status = "completed"
                task_id = None
                evidence = []

        runtime.sessions.append("assistant", reply, session_id=session_id)
        runtime.avatar_emotion = classify_avatar_emotion(reply, actions)
        return ChatResponse(
            reply=reply,
            provider=provider_name,
            actions=actions,
            memory_count=len(runtime.sessions.history(session_id=session_id)),
            mode=response_mode,
            status=status,
            task_id=task_id,
            evidence=evidence,
        )

    async def _classify_mode(self, message: str, requested_mode: str, context: str) -> str:
        supported = {
            "conversation", "research", "repository_analysis", "coding", "debugging",
            "testing", "build", "documentation", "android_development", "linux_development",
            "task_continuation", "system_diagnostics",
        }
        if requested_mode != "auto":
            normalized = requested_mode.strip().lower()
            return normalized if normalized in supported else "conversation"

        lowered = message.lower().strip()
        if lowered.startswith("/engineering "):
            return "coding"
        if any(term in lowered for term in ("stack trace", "bug", "exception", "debug", "fix failing", "root cause")):
            return "debugging"
        if any(term in lowered for term in ("write tests", "run tests", "pytest", "test suite", "unit test")):
            return "testing"
        if any(term in lowered for term in ("build ", "compile", "gradle", "make ")):
            return "build"
        if any(term in lowered for term in ("inspect repo", "analyze repository", "repository", "codebase", "source files")):
            return "repository_analysis"
        if any(term in lowered for term in ("implement", "fix ", "add ", "modify ", "create file", "patch", "refactor")):
            return "coding"

        try:
            classification = await self.runtime.model_gateway.generate(
                "Classify the request into exactly one label: conversation, research, repository_analysis, coding, debugging, testing, build, documentation, android_development, linux_development, task_continuation, system_diagnostics.",
                message,
                context,
            )
            candidate = classification.content.strip().lower().split()[0].rstrip(".,")
            if candidate in supported:
                return candidate
        except Exception:
            pass
        return "conversation"

    @staticmethod
    def _format_engineering_reply(result: dict[str, object]) -> str:
        status = str(result.get("status", "failed"))
        task_id = str(result.get("task_id", "unknown"))
        if status == "completed":
            return f"Engineering task {task_id} completed with independent verification evidence."
        if status == "blocked":
            return f"Engineering task {task_id} is blocked: {result.get('error', 'unknown blocker')}"
        if status == "cancelled":
            return f"Engineering task {task_id} was cancelled."
        return f"Engineering task {task_id} failed: {result.get('error', 'unknown error')}"