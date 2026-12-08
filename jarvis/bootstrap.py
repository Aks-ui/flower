"""Build components from config. Shared by the main entry point and the test scripts.

Audio and STT imports happen inside functions, so text-only mode and the brain test
never load sounddevice, openWakeWord or Whisper.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING

from jarvis.brain import Brain, CostTracker
from jarvis.config import Config
from jarvis.tools import default_registry

if TYPE_CHECKING:
    from jarvis.audio.mic import Microphone
    from jarvis.audio.recorder import SpeechRecorder
    from jarvis.audio.wakeword import WakeWordDetector
    from jarvis.stt.whisper import WhisperSTT


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    # The SDK's HTTP client is chatty at INFO.
    for noisy in ("httpx", "httpx2", "httpcore", "anthropic", "faster_whisper"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def build_brain(config: Config, on_escalate: Callable[[str], None] | None = None) -> Brain:
    costs = CostTracker(config.costs, config.resolve(config.costs.log_file))
    return Brain(config.brain, config.persona, default_registry(), costs, on_escalate=on_escalate)


def build_microphone(config: Config) -> Microphone:
    from jarvis.audio.mic import Microphone

    a = config.audio
    return Microphone(a.input_device, a.sample_rate, a.block_size, a.capture_rate)


def build_wake_word(config: Config) -> WakeWordDetector:
    from jarvis.audio.wakeword import WakeWordDetector

    return WakeWordDetector(config.wake_word.model, config.wake_word.threshold)


def build_recorder(config: Config) -> SpeechRecorder:
    from jarvis.audio.recorder import RecorderSettings, SpeechRecorder

    r = config.recording
    return SpeechRecorder(RecorderSettings(
        sample_rate=config.audio.sample_rate,
        max_seconds=r.max_seconds,
        start_timeout_s=r.start_timeout_s,
        end_silence_ms=r.end_silence_ms,
        min_speech_ms=r.min_speech_ms,
        vad_aggressiveness=r.vad_aggressiveness,
    ))


def build_stt(config: Config) -> WhisperSTT:
    from jarvis.stt.whisper import WhisperSTT

    return WhisperSTT(config.stt)
