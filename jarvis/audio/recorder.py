"""Record one spoken request, using voice activity detection to find where it ends.

  - Wait up to `start_timeout_s` for speech to begin (otherwise return None).
  - Once speech starts, stop after `end_silence_ms` of silence...
  - ...or at `max_seconds`, whichever comes first.
  - A short pre-roll is kept so the first syllable isn't clipped.
"""

from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from jarvis.audio.wakeword import AudioSource

log = logging.getLogger(__name__)

FRAME_MS = 20  # webrtcvad accepts 10, 20 or 30 ms frames
PRE_ROLL_MS = 300

SpeechClassifier = Callable[[bytes], bool]


@dataclass(frozen=True)
class RecorderSettings:
    sample_rate: int = 16000
    max_seconds: float = 10.0
    start_timeout_s: float = 4.0
    end_silence_ms: int = 800
    min_speech_ms: int = 250
    vad_aggressiveness: int = 2


def webrtc_classifier(sample_rate: int, aggressiveness: int) -> SpeechClassifier:
    import webrtcvad

    vad = webrtcvad.Vad(aggressiveness)
    return lambda frame: vad.is_speech(frame, sample_rate)


class SpeechRecorder:
    def __init__(self, settings: RecorderSettings, is_speech: SpeechClassifier | None = None) -> None:
        self.settings = settings
        self._is_speech = is_speech or webrtc_classifier(settings.sample_rate, settings.vad_aggressiveness)
        self._frame_len = settings.sample_rate * FRAME_MS // 1000

    def record(self, mic: AudioSource) -> np.ndarray | None:
        """Return the request as float32 audio in [-1, 1], or None if nothing was said."""
        s = self.settings
        max_frames = int(s.max_seconds * 1000 / FRAME_MS)
        start_timeout_frames = int(s.start_timeout_s * 1000 / FRAME_MS)
        end_silence_frames = s.end_silence_ms // FRAME_MS
        min_speech_frames = s.min_speech_ms // FRAME_MS

        pre_roll: deque[np.ndarray] = deque(maxlen=PRE_ROLL_MS // FRAME_MS)
        captured: list[np.ndarray] = []
        speech_frames = 0
        trailing_silence = 0
        started = False
        waited = 0

        for frame in self._frames(mic):
            speech = self._is_speech(frame.tobytes())
            if not started:
                pre_roll.append(frame)
                waited += 1
                if speech:
                    started = True
                    captured.extend(pre_roll)
                    speech_frames = 1
                elif waited >= start_timeout_frames:
                    log.info("No speech after %.1fs", s.start_timeout_s)
                    return None
                continue

            captured.append(frame)
            if speech:
                speech_frames += 1
                trailing_silence = 0
            else:
                trailing_silence += 1
            if trailing_silence >= end_silence_frames:
                break
            if len(captured) >= max_frames:
                log.info("Hit the %.0fs recording limit", s.max_seconds)
                break

        if speech_frames < min_speech_frames:
            log.info("Speech too short (%d ms); ignoring", speech_frames * FRAME_MS)
            return None
        audio = np.concatenate(captured).astype(np.float32) / 32768.0
        log.info("Recorded %.1fs", len(audio) / s.sample_rate)
        return audio

    def _frames(self, mic: AudioSource):
        """Re-chunk the mic's 80 ms blocks into 20 ms VAD frames."""
        while True:
            block = mic.read(timeout=None)
            for start in range(0, len(block) - self._frame_len + 1, self._frame_len):
                yield block[start:start + self._frame_len]
