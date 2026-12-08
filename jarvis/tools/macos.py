"""Thin, safe wrappers around macOS command-line tools.

Commands are always passed as argument lists (never through a shell), so a spoken
app or shortcut name can't inject anything.
"""

from __future__ import annotations

import subprocess

from jarvis.tools.registry import ToolError


def run(args: list[str], timeout: float = 15.0) -> str:
    """Run a command and return stdout. Raises ToolError on failure."""
    try:
        completed = subprocess.run(
            args, capture_output=True, text=True, timeout=timeout, check=False
        )
    except FileNotFoundError as exc:
        raise ToolError(f"{args[0]} is not available on this system") from exc
    except subprocess.TimeoutExpired as exc:
        raise ToolError(f"{args[0]} timed out after {timeout:.0f}s") from exc
    if completed.returncode != 0:
        message = (completed.stderr or completed.stdout).strip() or f"exit code {completed.returncode}"
        raise ToolError(message)
    return completed.stdout.strip()


def osascript(script: str, timeout: float = 10.0) -> str:
    return run(["osascript", "-e", script], timeout=timeout)
