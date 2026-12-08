"""Apple Shortcuts tools, using the `shortcuts` CLI."""

from jarvis.tools.macos import run
from jarvis.tools.registry import ToolError, ToolRegistry

MAX_LISTED = 200


def register(registry: ToolRegistry) -> None:
    @registry.tool(
        description=(
            "List the names of the user's Apple Shortcuts. Call this before run_shortcut "
            "when you are not sure of a shortcut's exact name."
        ),
    )
    def list_shortcuts() -> str:
        names = [line for line in run(["shortcuts", "list"]).splitlines() if line.strip()]
        if not names:
            return "No shortcuts found."
        listed = names[:MAX_LISTED]
        suffix = f" (and {len(names) - MAX_LISTED} more)" if len(names) > MAX_LISTED else ""
        return "\n".join(listed) + suffix

    @registry.tool(
        description="Run one of the user's Apple Shortcuts by its exact name.",
        params={"name": {"type": "string", "description": "Exact shortcut name."}},
    )
    def run_shortcut(name: str) -> str:
        name = name.strip()
        if not name:
            raise ToolError("No shortcut name given.")
        try:
            output = run(["shortcuts", "run", name], timeout=60)
        except ToolError as exc:
            raise ToolError(f"Shortcut {name!r} failed: {exc}") from exc
        return f"Ran shortcut {name}." + (f" Output: {output[:500]}" if output else "")
