"""Per-user conversation session storage."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Session:
    history: list[dict[str, Any]] = field(default_factory=list)
    pending_shell_command: str | None = None  # awaiting user confirmation


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = defaultdict(Session)

    def get(self, key: str) -> Session:
        return self._sessions[key]

    def clear(self, key: str) -> None:
        self._sessions[key] = Session()
