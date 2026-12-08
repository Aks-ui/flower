"""Tools Claude can call. To add a module, write a register() function and list it below."""

from jarvis.tools import apps, clock, shortcuts, volume
from jarvis.tools.registry import Tool, ToolError, ToolRegistry, ToolResult

BUILTIN_MODULES = (apps, shortcuts, volume, clock)


def default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    for module in BUILTIN_MODULES:
        module.register(registry)
    return registry


__all__ = ["Tool", "ToolError", "ToolRegistry", "ToolResult", "default_registry"]
