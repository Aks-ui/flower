"""Local speech-to-text with faster-whisper (CTranslate2, int8 on CPU)."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import numpy as np

from jarvis.config import STTConfig
from jarvis.stt.base import SpeechToText

log = logging.getLogger(__name__)


class WhisperSTT(SpeechToText):
    def __init__(self, config: STTConfig) -> None:
        from faster_whisper import WhisperModel

        started = time.perf_counter()
        # Downloads the model from Hugging Face the first time, then caches it.
        self._model = WhisperModel(
            config.model,
            device=config.device,
            compute_type=config.compute_type,
            cpu_threads=config.cpu_threads,
        )
        self._beam_size = config.beam_size
        self._language = "en" if config.model.endswith(".en") else None
        log.info("Loaded Whisper %s in %.1fs", config.model, time.perf_counter() - started)

    def transcribe(self, audio: np.ndarray | str | Path) -> str:
        started = time.perf_counter()
        source = str(audio) if isinstance(audio, Path) else audio
        segments, _ = self._model.transcribe(
            source,
            beam_size=self._beam_size,
            language=self._language,
            condition_on_previous_text=False,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        log.info("Transcribed in %.2fs: %r", time.perf_counter() - started, text)
        return text
