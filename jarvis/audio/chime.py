"""A short, soft two-note chime to say 'I'm listening'. Generated, so there's no asset file."""

from __future__ import annotations

import numpy as np

SAMPLE_RATE = 44100


def chime_waveform(volume: float = 0.25) -> np.ndarray:
    notes = [(880.0, 0.07), (1318.5, 0.11)]  # A5 then E6
    parts = []
    for freq, seconds in notes:
        t = np.arange(int(SAMPLE_RATE * seconds)) / SAMPLE_RATE
        tone = np.sin(2 * np.pi * freq * t)
        fade = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.01)  # 10 ms fades avoid clicks
        parts.append(tone * fade)
    return (np.concatenate(parts) * volume).astype(np.float32)


def play_chime() -> None:
    import sounddevice as sd

    sd.play(chime_waveform(), SAMPLE_RATE, blocking=True)
