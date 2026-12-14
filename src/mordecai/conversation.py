from __future__ import annotations

from mordecai.models import ConversationEntry
from mordecai.store import StateStore


class ConversationSessionManager:
    """Manage the existing shared conversation in the configured state store."""

    def __init__(self, store: StateStore) -> None:
        self.store = store

    def append(self, role: str, content: str) -> None:
        self.store.append_conversation(ConversationEntry(role=role, content=content))

    def history(self) -> list[ConversationEntry]:
        return self.store.read_conversation()