"""Abstract base for all channel adapters."""
from __future__ import annotations

from abc import ABC, abstractmethod


class BaseChannel(ABC):
    @abstractmethod
    async def start(self) -> None:
        """Start the channel (block or run background tasks)."""
