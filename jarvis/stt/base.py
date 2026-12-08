from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np


class SpeechToText(ABC):
    @abstractmethod
    def transcribe(self, audio: np.ndarray | str | Path) -> str:
        """Transcribe 16 kHz float32 mono audio, or an audio file, to text."""
