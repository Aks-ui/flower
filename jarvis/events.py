"""Assistant state changes, broadcast to anyone who cares.

Phase 1 only logs them. Later phases subscribe here: the HUD and Nanoleaf react to
states, and barge-in watches for SPEAKING.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

log = logging.getLogger(__name__)


class State(str, Enum):
    IDLE = "idle"                  # waiting for the wake word
    LISTENING = "listening"        # recording the request
    TRANSCRIBING = "transcribing"
    THINKING = "thinking"          # waiting on Claude / running tools
    SPEAKING = "speaking"


@dataclass(frozen=True)
class StateEvent:
    state: State
    detail: dict[str, Any] = field(default_factory=dict)


Listener = Callable[[StateEvent], None]


class EventBus:
    """A tiny synchronous pub/sub. Listeners must be quick and must not raise."""

    def __init__(self) -> None:
        self._listeners: list[Listener] = []
        self._lock = threading.Lock()
        self.state = State.IDLE

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        with self._lock:
            self._listeners.append(listener)

        def unsubscribe() -> None:
            with self._lock:
                self._listeners.remove(listener)

        return unsubscribe

    def emit(self, state: State, **detail: Any) -> None:
        self.state = state
        event = StateEvent(state, detail)
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(event)
            except Exception:  # a broken HUD must never take down the voice loop
                log.exception("Event listener failed")
