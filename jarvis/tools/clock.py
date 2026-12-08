"""Date and time. This is a tool, not part of the prompt, so the system prompt stays cacheable."""

from datetime import datetime

from jarvis.tools.registry import ToolRegistry


def register(registry: ToolRegistry) -> None:
    @registry.tool(description="Get the current local date, time and timezone.")
    def get_datetime() -> str:
        now = datetime.now().astimezone()
        return now.strftime("%A %-d %B %Y, %H:%M (%Z)")
