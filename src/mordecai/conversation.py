from __future__ import annotations

from mordecai.models import ConversationEntry
from mordecai.store import StateStore


class ConversationSessionManager:
    """Manage the existing shared conversation in the configured state store."""

    def __init__(self, store: StateStore) -> None:
        self.store = store

    def append(
        self,
        role: str,
        content: str,
        session_id: str | None = None,
        profile_id: str = "mordecai",
        expression_id: str = "neutral",
        message_id: str | None = None,
    ) -> None:
        key = self.normalize_session_id(session_id)
        self.store.append_conversation(
            ConversationEntry(
                role=role,
                content=content,
                session_id=key,
                profile_id=profile_id,
                expression_id=expression_id,
                message_id=message_id,
            )
        )

    def history(self, session_id: str | None = None) -> list[ConversationEntry]:
        key = self.normalize_session_id(session_id)
        return self.store.read_conversation(session_id=key)

    @staticmethod
    def normalize_session_id(session_id: str | None) -> str:
        if session_id is None:
            return "default"
        normalized = session_id.strip()
        if not normalized:
            return "default"
        if len(normalized) > 128:
            raise ValueError("session_id must be at most 128 characters")
        if any(char in normalized for char in "/\\\x00\n\r"):
            raise ValueError("session_id contains unsupported characters")
        return normalized