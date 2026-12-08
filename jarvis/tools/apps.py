"""Application tools."""

from jarvis.tools.macos import run
from jarvis.tools.registry import ToolError, ToolRegistry


def register(registry: ToolRegistry) -> None:
    @registry.tool(
        description=(
            "Open (or bring to the front) a macOS application by name, "
            "e.g. 'Safari', 'Spotify', 'Visual Studio Code'."
        ),
        params={"name": {"type": "string", "description": "The application's name."}},
    )
    def open_app(name: str) -> str:
        name = name.strip()
        if not name:
            raise ToolError("No application name given.")
        try:
            run(["open", "-a", name])
        except ToolError as exc:
            raise ToolError(f"Couldn't open {name!r}: {exc}") from exc
        return f"Opened {name}."
