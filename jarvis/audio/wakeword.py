"""Local wake word detection with openWakeWord's pre-trained 'hey_jarvis' model.

Runs on the ONNX runtime (the tflite runtime is Linux-only). It costs a few percent of
one CPU core, and audio is only inspected here: nothing leaves the Mac.
"""

from __future__ import annotations

import logging
from typing import Protocol

import numpy as np

log = logging.getLogger(__name__)


class AudioSource(Protocol):
    def read(self, timeout: float | None = ...) -> np.ndarray: ...


class WakeWordDetector:
    def __init__(self, model_name: str = "hey_jarvis", threshold: float = 0.5) -> None:
        from openwakeword.model import Model
        from openwakeword.utils import download_models

        # Downloads the model (and its feature extractors) the first time only.
        download_models(model_names=[model_name])
        self._model = Model(wakeword_models=[model_name], inference_framework="onnx")
        self.threshold = threshold

    def score(self, frame: np.ndarray) -> float:
        """Feed one 80 ms int16 frame and return the wake word score (0..1)."""
        scores = self._model.predict(frame)
        return float(max(scores.values())) if scores else 0.0

    def wait(self, mic: AudioSource) -> float:
        """Block until the wake word is heard. Returns the score that fired."""
        self.reset()
        while True:
            score = self.score(mic.read(timeout=None))
            if score >= self.threshold:
                log.info("Wake word detected (score %.2f)", score)
                return score

    def reset(self) -> None:
        """Clear the model's rolling buffers so the last detection can't re-fire."""
        self._model.reset()
