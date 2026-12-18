"""Memory storage interface.

Stage 1 keeps memory only for the current session (in a Python dict).
Stage 2 will add a Google Drive backed store. Because both will follow the
same ``MemoryStore`` interface, the rest of PEGASUS will not need to change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class MemoryStore(ABC):
    """Abstract base class: any memory backend must provide these methods."""

    @abstractmethod
    def remember(self, key: str, value: Any) -> None:
        """Store ``value`` under ``key`` (overwriting any old value)."""

    @abstractmethod
    def recall(self, key: str, default: Any = None) -> Any:
        """Return the value for ``key``, or ``default`` if it is unknown."""

    @abstractmethod
    def forget(self, key: str) -> bool:
        """Delete ``key``. Return True if something was deleted."""

    @abstractmethod
    def items(self) -> dict[str, Any]:
        """Return a copy of everything stored."""

    @abstractmethod
    def clear(self) -> None:
        """Delete everything."""
