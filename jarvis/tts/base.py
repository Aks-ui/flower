from __future__ import annotations

from abc import ABC, abstractmethod


class TextToSpeech(ABC):
    """Swappable voice. Implementations must make stop() safe to call from another
    thread. That's the hook barge-in (Phase 2) will use to interrupt Jarvis."""

    @abstractmethod
    def speak(self, text: str, wait: bool = True) -> None:
        """Say `text`. Waits for any earlier speech to finish first."""

    @abstractmethod
    def stop(self) -> None:
        """Stop speaking immediately."""

    @property
    @abstractmethod
    def is_speaking(self) -> bool: ...

    def wait(self) -> None:
        """Block until current speech finishes."""
