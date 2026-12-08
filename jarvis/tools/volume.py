"""System output volume, using AppleScript Standard Additions (no Automation prompt)."""

from jarvis.tools.macos import osascript
from jarvis.tools.registry import ToolError, ToolRegistry


def read_volume() -> tuple[int, bool]:
    raw = osascript("set s to get volume settings\n"
                    "return (output volume of s as text) & \",\" & (output muted of s as text)")
    level, muted = raw.split(",")
    if level == "missing value":  # e.g. an output device without software volume
        raise ToolError("The current output device doesn't report a volume level.")
    return int(level), muted.strip() == "true"


def register(registry: ToolRegistry) -> None:
    @registry.tool(description="Get the current system output volume (0-100) and mute state.")
    def get_volume() -> str:
        level, muted = read_volume()
        return f"Volume is {level}%" + (" (muted)." if muted else ".")

    @registry.tool(
        description=(
            "Set the system output volume. For relative requests ('a bit louder') call "
            "get_volume first, then set an absolute level (a 'bit' is about 10). "
            "Setting a level above 0 also unmutes."
        ),
        params={"level": {"type": "integer", "description": "Volume from 0 to 100."}},
    )
    def set_volume(level: int) -> str:
        level = max(0, min(100, int(level)))
        osascript(f"set volume output volume {level} without output muted")
        return f"Volume set to {level}%."
