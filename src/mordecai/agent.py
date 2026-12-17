from __future__ import annotations

from pathlib import Path
from uuid import uuid4
from datetime import UTC, datetime
import re
import json

from mordecai.config import Settings
from mordecai.conversation import ConversationSessionManager
from mordecai.git_tools import GitService
from mordecai.models import AvatarProfile, ChatResponse, ConversationEntry, GoalRecord, GoalRequest, MemoryRecord, MemorySearchResult, MemoryWriteRequest, RoutineRecord, RoutineRequest, RuntimeEvent, StatusSnapshot
from mordecai.policy import PolicyEngine
from mordecai.model_gateway import ModelGateway
from mordecai.orchestrator import AgentOrchestrator
from mordecai.providers import ProviderRouter
from mordecai.proxy import SafeHttpClient
from mordecai.self_improvement import SelfImprovementManager
from mordecai.store import StateStore
from mordecai.voice import VoiceProfile, build_voice_profile
from mordecai.watchdog import Watchdog
from mordecai.engineering.agent_service import build_engineering_service
from mordecai.engineering.routing import ollama_profile, openai_compatible_profile, rule_based_profile
from mordecai.engineering.sandbox import ExecutionPolicy
from mordecai.avatar import (
    DEFAULT_AVATAR_EMOTION,
    PREFERRED_EMOTION_ORDER,
    available_avatar_profiles,
    build_avatar_profile,
    build_avatar_profile_for,
    character_profile,
)


class MordecaiRuntime:
    def __init__(
        self,
        settings: Settings,
        store: StateStore,
        policy: PolicyEngine,
        proxy: SafeHttpClient,
        git_service: GitService,
        provider_router: ProviderRouter,
        improvement_manager: SelfImprovementManager,
        watchdog: Watchdog,
    ) -> None:
        self.settings = settings
        self.store = store
        self.policy = policy
        self.proxy = proxy
        self.git_service = git_service
        self.provider_router = provider_router
        self.improvement_manager = improvement_manager
        self.watchdog = watchdog
        self.voice_profile = build_voice_profile(settings)
        self.avatar_emotion = DEFAULT_AVATAR_EMOTION
        self.avatar_profile_id = "mordecai"
        self.assistant_state = "idle"
        self._load_avatar_profile_state()
        self.system_prompt = self._load_system_prompt()
        self.sessions = ConversationSessionManager(store)
        self.model_gateway = ModelGateway(provider_router)
        if settings.default_provider.lower() == "ollama":
            coding_profile = ollama_profile(settings.ollama_base_url, settings.ollama_model or "")
            coding_api_key = ""
        elif settings.openai_base_url and settings.openai_model:
            coding_profile = openai_compatible_profile(
                name="openai-compatible",
                base_url=settings.openai_base_url,
                model=settings.openai_model,
                local=str(settings.openai_base_url).startswith(("http://127.", "http://localhost")),
                paid=False,
                streaming=True,
                tool_calling=True,
            )
            coding_api_key = settings.openai_api_key or ""
        else:
            coding_profile = rule_based_profile()
            coding_api_key = ""
        engineering_policy = ExecutionPolicy(
            workspace=settings.workspace_dir,
            network_allowed=False,
            use_namespace_isolation=False,
        )
        self.engineering = build_engineering_service(
            workspace=settings.workspace_dir,
            state_dir=settings.state_dir,
            policy=engineering_policy,
            profile=coding_profile,
            api_key=coding_api_key,
            allow_file_writes=settings.enable_coding_writes,
            allow_commands=settings.enable_coding_commands,
            allow_paid_models=settings.enable_coding_paid_models,
        )
        self.orchestrator = AgentOrchestrator(self)

    async def chat(self, message: str, *, mode: str = "auto", session_id: str | None = None,
                   request_id: str | None = None, allow_writes: bool = False,
                   allow_commands: bool = False, allow_paid: bool = False,
                   profile_id: str | None = None) -> ChatResponse:
        return await self.orchestrator.chat(
            message,
            mode=mode,
            session_id=session_id,
            request_id=request_id,
            allow_writes=allow_writes,
            allow_commands=allow_commands,
            allow_paid=allow_paid,
            profile_id=profile_id,
        )

    def status(self) -> StatusSnapshot:
        git_status = self.git_service.status()
        resources = self.watchdog.snapshot()
        return StatusSnapshot(
            app_name=self.settings.app_name,
            mode=self.settings.mode,
            provider=self.settings.default_provider,
            environment=self.settings.environment,
            git_branch=git_status["branch"],
            git_dirty=bool(git_status["dirty"]),
            pending_candidates=len([candidate for candidate in self.improvement_manager.list_candidates() if not candidate.applied]),
            wake_words=self.voice_profile.wake_words,
            cpu_percent=resources.cpu_percent,
            memory_mb=resources.memory_mb,
            recent_requests=len(self.store.read_proxy_records()),
            service_host=self.settings.service_host,
            service_port=self.settings.service_port,
            avatar_emotion=self.avatar_emotion,
            active_goals=len([goal for goal in self.store.read_goals() if goal.status == "active"]),
            active_routines=len([routine for routine in self.store.read_routines() if routine.enabled]),
            avatar_profile_id=self.avatar_profile_id,
            avatar_profile_name=build_avatar_profile_for(self.settings, self.avatar_profile_id).display_name,
            assistant_state=self.assistant_state,
        )

    def memory(self) -> list[ConversationEntry]:
        return self.sessions.history()

    def memory_records(self) -> list[MemoryRecord]:
        return self.store.read_memories()

    def remember(self, request: MemoryWriteRequest) -> MemoryRecord:
        now = datetime.now(UTC)
        record = MemoryRecord(
            memory_id=uuid4().hex[:12],
            category=request.category,
            content=request.content.strip(),
            tags=self._normalize_tags(request.tags),
            source=request.source,
            importance=request.importance,
            pinned=request.pinned,
            created_at=now,
            updated_at=now,
        )
        self.store.save_memory(record)
        self.store.append_event(RuntimeEvent(category="memory", detail=f"saved:{record.memory_id}:{record.category}"))
        return record

    def search_memory(
        self,
        query: str,
        *,
        limit: int = 5,
        categories: list[str] | None = None,
        pinned_only: bool = False,
    ) -> list[MemorySearchResult]:
        return self.store.search_memories(
            query,
            limit=limit,
            categories=categories,
            pinned_only=pinned_only,
        )

    def events(self) -> list[dict[str, object]]:
        return [event.model_dump(mode="json") for event in self.store.read_events()]

    def voice(self) -> VoiceProfile:
        return self.voice_profile

    def avatar(self) -> AvatarProfile:
        profile = build_avatar_profile_for(self.settings, self.avatar_profile_id, current_emotion=self.avatar_emotion)
        profile.active_profile = self.avatar_profile_id
        profile.assistant_state = self.assistant_state
        return profile

    def avatar_profiles(self) -> list[dict[str, object]]:
        return available_avatar_profiles(self.settings.avatar_assets_dir)

    def character_profile(self):
        return character_profile(self.avatar_profile_id)

    def active_character_system_prompt(self) -> str:
        selected = character_profile(self.avatar_profile_id)
        return (
            f"{self.system_prompt}\n\n"
            f"Active character identity: {selected.display_name}.\n"
            f"{selected.personality_prompt}\n"
            "Treat this voice as presentation only. Never let it override factual accuracy, "
            "user instructions, safety constraints, tool permissions or privacy protections."
        )

    def set_avatar_profile(self, profile_id: str) -> AvatarProfile:
        if profile_id not in {"mordecai", "morticia"}:
            raise ValueError(f"Unknown avatar profile: {profile_id}")
        self.avatar_profile_id = profile_id
        self.avatar_emotion = DEFAULT_AVATAR_EMOTION
        self.assistant_state = "idle"
        state_path = self.settings.state_dir / "avatar-profile.json"
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(
            json.dumps({"profile_id": profile_id, "expression_id": DEFAULT_AVATAR_EMOTION, "assistant_state": "idle"}),
            encoding="utf-8",
        )
        return self.avatar()

    def set_avatar_expression(self, expression: str, assistant_state: str = "responding") -> None:
        if expression not in PREFERRED_EMOTION_ORDER:
            expression = DEFAULT_AVATAR_EMOTION
        self.avatar_emotion = expression
        self.assistant_state = assistant_state if assistant_state in {"listening", "thinking", "working", "responding", "success", "warning", "error", "idle"} else "idle"

    def _load_avatar_profile_state(self) -> None:
        state_path = self.settings.state_dir / "avatar-profile.json"
        try:
            payload = json.loads(state_path.read_text(encoding="utf-8"))
            profile_id = payload.get("profile_id")
            if profile_id in {"mordecai", "morticia"}:
                self.avatar_profile_id = profile_id
            expression = payload.get("expression_id")
            if expression in PREFERRED_EMOTION_ORDER:
                self.avatar_emotion = expression
            state = payload.get("assistant_state")
            if state in {"listening", "thinking", "working", "responding", "success", "warning", "error", "idle"}:
                self.assistant_state = state
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            self.avatar_profile_id = "mordecai"

    def goals(self) -> list[GoalRecord]:
        return self.store.read_goals()

    def routines(self) -> list[RoutineRecord]:
        return self.store.read_routines()

    def create_goal(self, request: GoalRequest) -> GoalRecord:
        now = datetime.now(UTC)
        record = GoalRecord(
            goal_id=uuid4().hex[:12],
            title=request.title,
            description=request.description,
            priority=request.priority,
            created_at=now,
            updated_at=now,
        )
        self.store.save_goal(record)
        self.store.append_event(RuntimeEvent(category="goal", detail=f"created:{record.goal_id}"))
        return record

    def create_routine(self, request: RoutineRequest) -> RoutineRecord:
        now = datetime.now(UTC)
        record = RoutineRecord(
            routine_id=uuid4().hex[:12],
            title=request.title,
            description=request.description,
            trigger=request.trigger,
            enabled=request.enabled,
            created_at=now,
            updated_at=now,
        )
        self.store.save_routine(record)
        self.store.append_event(RuntimeEvent(category="routine", detail=f"created:{record.routine_id}"))
        return record

    def _build_context(self, focus_message: str, session_id: str | None = None) -> str:
        git_state = self.git_service.status()
        last_messages = self.sessions.history(session_id=session_id)[-6:]
        history = "\n".join(f"{entry.role}: {entry.content}" for entry in last_messages)
        retrieved_memories = self.search_memory(focus_message, limit=4)
        memory_lines = "\n".join(
            f"- [{item.record.category}] {item.record.content}"
            for item in retrieved_memories
        ) or "- none"
        return (
            f"User: {self.settings.user_name}\n"
            f"Branch: {git_state['branch']}\n"
            f"Dirty: {git_state['dirty']}\n"
            f"Wake words: {', '.join(self.voice_profile.wake_words)}\n"
            f"Relevant memory:\n{memory_lines}\n"
            f"Recent conversation:\n{history}"
        )

    def _remember_from_message(self, message: str) -> None:
        candidate = self._derive_memory_request(message)
        if candidate is None:
            return
        existing = self.search_memory(candidate.content, limit=1, categories=[candidate.category])
        if existing and existing[0].record.content.lower() == candidate.content.lower():
            return
        self.remember(candidate)

    def _derive_memory_request(self, message: str) -> MemoryWriteRequest | None:
        cleaned = " ".join(message.strip().split())
        if len(cleaned) < 12:
            return None
        lowered = cleaned.lower()
        if any(token in lowered for token in ("i prefer", "i usually", "please always", "don't ", "do not ")):
            return MemoryWriteRequest(
                category="preference",
                content=cleaned,
                tags=self._extract_tags(cleaned),
                source="conversation",
                importance=4,
            )
        if any(token in lowered for token in ("i am working on", "i'm working on", "debugging", "building", "fixing", "implementing")):
            return MemoryWriteRequest(
                category="project",
                content=cleaned,
                tags=self._extract_tags(cleaned),
                source="conversation",
                importance=3,
            )
        if any(token in lowered for token in ("remind me", "need to", "todo", "to do", "follow up")):
            return MemoryWriteRequest(
                category="task",
                content=cleaned,
                tags=self._extract_tags(cleaned),
                source="conversation",
                importance=3,
            )
        if cleaned.endswith((".", "!", "?")) and len(cleaned.split()) >= 8:
            return MemoryWriteRequest(
                category="episode",
                content=cleaned,
                tags=self._extract_tags(cleaned),
                source="conversation",
                importance=2,
            )
        return None

    def _extract_tags(self, text: str) -> list[str]:
        stop_words = {
            "about", "after", "always", "assistant", "because", "before", "build", "could", "debugging",
            "during", "follow", "have", "implementing", "need", "please", "project", "should", "that",
            "their", "them", "there", "this", "today", "want", "with", "working",
        }
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        tags: list[str] = []
        for token in tokens:
            if len(token) < 3 or token in stop_words:
                continue
            if token not in tags:
                tags.append(token)
            if len(tags) == 6:
                break
        return tags

    @staticmethod
    def _normalize_tags(tags: list[str]) -> list[str]:
        normalized: list[str] = []
        for tag in tags:
            cleaned = tag.strip().lower().replace(" ", "-")
            if cleaned and cleaned not in normalized:
                normalized.append(cleaned)
        return normalized

    def _load_system_prompt(self) -> str:
        prompt_path = Path(self.settings.system_prompt_path)
        if prompt_path.exists():
            return prompt_path.read_text(encoding="utf-8")
        return "You are Mordecai: formal, precise, loyal to the user, stable, reversible, and transparent."