"""Temporary, in-process memory that disappears when PEGASUS exits."""

from __future__ import annotations

from typing import Any

from pegasus.memory.base import MemoryStore


class SessionMemory(MemoryStore):
    """A ``MemoryStore`` backed by a plain dictionary (session only)."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    def remember(self, key: str, value: Any) -> None:
        self._data[key.lower()] = value

    def recall(self, key: str, default: Any = None) -> Any:
        return self._data.get(key.lower(), default)

    def forget(self, key: str) -> bool:
        return self._data.pop(key.lower(), None) is not None

    def items(self) -> dict[str, Any]:
        return dict(self._data)

    def clear(self) -> None:
        self._data.clear()
