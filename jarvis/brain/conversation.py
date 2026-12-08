"""Short-term memory: the last N turns, forgotten after a few minutes of silence.

A "turn" is every message from one user request through the final reply, including
tool calls and results, so follow-ups such as "and turn it up" can see what was done.

Before a completed turn is stored, its thinking and fallback blocks are removed. Claude's
thinking blocks are only valid while everything sent before them is unchanged. Trimming
old turns changes that prefix, so replaying old thinking could be rejected. Text,
tool_use and tool_result blocks are all the follow-ups need.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from typing import Any

Message = dict[str, Any]

KEPT_BLOCK_TYPES = {"text", "tool_use", "tool_result"}


class Conversation:
    def __init__(
        self,
        max_turns: int = 10,
        idle_reset_s: float = 180.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._turns: deque[list[Message]] = deque(maxlen=max_turns)
        self._idle_reset_s = idle_reset_s
        self._clock = clock
        self._last_activity: float | None = None

    def __len__(self) -> int:
        return len(self._turns)

    def is_stale(self) -> bool:
        return (
            self._last_activity is not None
            and self._clock() - self._last_activity > self._idle_reset_s
        )

    def reset_if_stale(self) -> bool:
        """Forget everything if the user has been quiet too long. Returns True if reset."""
        if self.is_stale():
            self.clear()
            return True
        return False

    def clear(self) -> None:
        self._turns.clear()
        self._last_activity = None

    def history(self) -> list[Message]:
        """All stored messages, oldest first, as fresh dicts that are safe to extend."""
        return [dict(message) for turn in self._turns for message in turn]

    def add_turn(self, messages: list[Message]) -> None:
        cleaned = [m for m in (_clean_message(m) for m in messages) if m is not None]
        if cleaned:
            self._turns.append(cleaned)
        self._last_activity = self._clock()


def _clean_message(message: Message) -> Message | None:
    content = message["content"]
    if isinstance(content, str):
        return {"role": message["role"], "content": content}
    blocks = [_to_dict(block) for block in content]
    blocks = [block for block in blocks if block.get("type") in KEPT_BLOCK_TYPES]
    if not blocks:
        return None
    return {"role": message["role"], "content": blocks}


def _to_dict(block: Any) -> dict[str, Any]:
    """Convert an SDK content block to a plain request dict (only the request fields)."""
    if isinstance(block, dict):
        return block
    block_type = getattr(block, "type", None)
    if block_type == "text":
        return {"type": "text", "text": block.text}
    if block_type == "tool_use":
        return {"type": "tool_use", "id": block.id, "name": block.name, "input": block.input}
    return {"type": block_type}
