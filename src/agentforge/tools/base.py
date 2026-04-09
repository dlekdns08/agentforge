"""Base tool and registry for the pluggable tool system."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

from agentforge.models import ToolCall


class BaseTool(ABC):
    """Abstract base class for agent tools."""

    name: str
    description: str

    @abstractmethod
    async def run(self, **kwargs: Any) -> Any:
        """Execute the tool with given arguments."""
        ...

    @property
    def schema(self) -> dict[str, Any]:
        """Return the tool's JSON schema for Claude's tool use."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    @property
    @abstractmethod
    def input_schema(self) -> dict[str, Any]:
        """Return the JSON schema for tool inputs."""
        ...

    async def __call__(self, **kwargs: Any) -> ToolCall:
        start = time.perf_counter()
        try:
            result = await self.run(**kwargs)
            return ToolCall(
                tool_name=self.name,
                arguments=kwargs,
                result=result,
                duration_ms=(time.perf_counter() - start) * 1000,
            )
        except Exception as e:
            return ToolCall(
                tool_name=self.name,
                arguments=kwargs,
                error=str(e),
                duration_ms=(time.perf_counter() - start) * 1000,
            )


class ToolRegistry:
    """Global registry for available tools."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        return list(self._tools.keys())

    def get_schemas(self, names: list[str] | None = None) -> list[dict[str, Any]]:
        if names is None:
            return [t.schema for t in self._tools.values()]
        return [self._tools[n].schema for n in names if n in self._tools]

    def __contains__(self, name: str) -> bool:
        return name in self._tools


registry = ToolRegistry()
