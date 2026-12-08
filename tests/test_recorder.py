import numpy as np

from jarvis.audio.recorder import RecorderSettings, SpeechRecorder

BLOCK = 1280  # 80 ms at 16 kHz = four 20 ms VAD frames


class ScriptedMic:
    """Blocks whose samples are 1 for speech and 0 for silence, per 80 ms block."""

    def __init__(self, pattern: str) -> None:
        self._blocks = [np.full(BLOCK, 1 if c == "S" else 0, dtype=np.int16) for c in pattern]
        self.reads = 0

    def read(self, timeout=None):
        self.reads += 1
        if not self._blocks:
            return np.zeros(BLOCK, dtype=np.int16)
        return self._blocks.pop(0)


def is_speech(frame: bytes) -> bool:
    return any(frame)


def recorder(**overrides) -> SpeechRecorder:
    settings = RecorderSettings(end_silence_ms=400, min_speech_ms=160, start_timeout_s=1.0, **overrides)
    return SpeechRecorder(settings, is_speech=is_speech)


def test_stops_after_trailing_silence():
    audio = recorder().record(ScriptedMic("..SSSS" + "." * 20))
    assert audio is not None
    seconds = len(audio) / 16000
    # 0.16 s pre-roll + 0.32 s speech + 0.4 s trailing silence
    assert 0.8 < seconds < 1.0


def test_returns_none_when_nothing_said():
    mic = ScriptedMic("." * 50)
    assert recorder().record(mic) is None
    assert mic.reads <= 13  # gave up at the 1 s start timeout


def test_ignores_very_short_noise():
    assert recorder().record(ScriptedMic("S" + "." * 20)) is None


def test_caps_at_max_seconds():
    audio = recorder(max_seconds=2.0).record(ScriptedMic("S" * 100))
    assert audio is not None
    assert len(audio) / 16000 <= 2.0
