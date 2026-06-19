from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class ToolResult:
    name: str
    data: Any
    summary: str


class ToolRegistry:
    """MCP-style local tool registry.

    The agent does not directly know Jira, CI/CD, Git, or codebase internals.
    It asks a named tool for data. This is the same integration pattern you can
    later replace with real MCP servers or enterprise APIs.
    """

    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., ToolResult]] = {}

    def register(self, name: str, fn: Callable[..., ToolResult]) -> None:
        self._tools[name] = fn

    def call(self, name: str, **kwargs: Any) -> ToolResult:
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name}")
        return self._tools[name](**kwargs)

    def names(self) -> list[str]:
        return sorted(self._tools.keys())
