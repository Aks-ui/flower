"""A registry of tools Claude can call.

Adding a tool means writing one decorated function:

    @registry.tool(
        description="Open a macOS application by name.",
        params={"name": {"type": "string", "description": "App name, e.g. Safari"}},
    )
    def open_app(name: str) -> str:
        ...
        return "Opened Safari."

The function's keyword arguments match `params`, and it returns a short string for
Claude to read. Raise ToolError for failures the model should hear about. Any other
exception is reported as an internal error.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)

ToolHandler = Callable[..., str]


class ToolError(Exception):
    """A failure the model should be told about (e.g. 'No app called Sfari')."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    params: dict[str, dict[str, Any]]
    handler: ToolHandler

    def definition(self) -> dict[str, Any]:
        """The tool definition in Messages API format (strict schema)."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": {
                "type": "object",
                "properties": self.params,
                "required": list(self.params),
                "additionalProperties": False,
            },
            "strict": True,
        }


@dataclass(frozen=True)
class ToolResult:
    content: str
    is_error: bool = False


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> Tool:
        if tool.name in self._tools:
            raise ValueError(f"Tool {tool.name!r} is already registered")
        self._tools[tool.name] = tool
        return tool

    def tool(
        self,
        description: str,
        params: dict[str, dict[str, Any]] | None = None,
        name: str | None = None,
    ) -> Callable[[ToolHandler], ToolHandler]:
        """Decorator form of register(). The tool name defaults to the function name."""

        def decorator(func: ToolHandler) -> ToolHandler:
            self.register(Tool(name or func.__name__, description, params or {}, func))
            return func

        return decorator

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def definitions(self) -> list[dict[str, Any]]:
        """Definitions in registration order. The order is stable, so the prompt cache holds."""
        return [tool.definition() for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(f"Unknown tool: {name}", is_error=True)
        try:
            return ToolResult(tool.handler(**arguments))
        except ToolError as exc:
            log.info("Tool %s failed: %s", name, exc)
            return ToolResult(str(exc), is_error=True)
        except Exception as exc:
            log.exception("Tool %s crashed", name)
            return ToolResult(f"Internal error in {name}: {exc}", is_error=True)
