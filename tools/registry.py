"""Tool registry: registration and dispatch with least-privilege enforcement."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


class ToolPermissionError(PermissionError):
    """Raised when an agent invokes a tool outside its allowed_tools."""


@dataclass
class ToolRegistry:
    _tools: dict[str, Callable[..., Any]] = field(default_factory=dict)

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._tools[name] = fn

    def has(self, name: str) -> bool:
        return name in self._tools

    def names(self) -> list[str]:
        return sorted(self._tools)

    def invoke(self, name: str, allowed_tools: list[str], *args: Any, **kwargs: Any) -> Any:
        if name not in allowed_tools:
            raise ToolPermissionError(f"Tool '{name}' not permitted for this agent")
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered")
        return self._tools[name](*args, **kwargs)
