"""A continuously open microphone that hands out fixed-size 16 kHz int16 blocks.

PortAudio calls our callback on its own thread, and the callback pushes blocks onto a
bounded queue. When nobody is reading (e.g. while Jarvis speaks), the oldest audio is
dropped, so the queue never grows and stale audio is never processed.
"""

from __future__ import annotations

import logging
import queue
from types import TracebackType
from typing import Self

import numpy as np
import sounddevice as sd

from jarvis.audio.devices import find_input_device

log = logging.getLogger(__name__)


class Microphone:
    def __init__(
        self,
        device: str | None = None,
        sample_rate: int = 16000,
        block_size: int = 1280,
        capture_rate: int | None = None,
        max_queued_blocks: int = 64,
    ) -> None:
        self.sample_rate = sample_rate
        self.block_size = block_size
        self._capture_rate = capture_rate or sample_rate
        self._capture_block = block_size * self._capture_rate // sample_rate
        self._device = find_input_device(device)
        self._queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=max_queued_blocks)
        self._stream: sd.InputStream | None = None

    def start(self) -> None:
        if self._stream is not None:
            return
        self._stream = sd.InputStream(
            device=self._device,
            samplerate=self._capture_rate,
            channels=1,
            dtype="int16",
            blocksize=self._capture_block,
            callback=self._on_audio,
        )
        self._stream.start()

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self.stop()

    def read(self, timeout: float | None = 2.0) -> np.ndarray:
        """Next block of `block_size` int16 samples at `sample_rate`."""
        block = self._queue.get(timeout=timeout)
        if self._capture_rate != self.sample_rate:
            block = resample(block, self.block_size)
        return block

    def flush(self) -> None:
        """Throw away queued audio (e.g. Jarvis's own voice after it finishes speaking)."""
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                return

    def _on_audio(self, indata: np.ndarray, frames: int, time_info: object, status: sd.CallbackFlags) -> None:
        if status:
            log.debug("Input status: %s", status)
        block = indata[:, 0].copy()
        try:
            self._queue.put_nowait(block)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._queue.put_nowait(block)


def resample(block: np.ndarray, target_len: int) -> np.ndarray:
    """Linear-interpolation resample. Good enough for speech at 48 kHz to 16 kHz."""
    source = np.arange(len(block))
    target = np.linspace(0, len(block) - 1, target_len)
    return np.interp(target, source, block.astype(np.float32)).astype(np.int16)


def rms_dbfs(block: np.ndarray) -> float:
    """Loudness of an int16 block in dBFS (0 = full scale, about -90 = silence)."""
    samples = block.astype(np.float32) / 32768.0
    rms = float(np.sqrt(np.mean(samples**2))) if samples.size else 0.0
    return 20 * np.log10(max(rms, 1e-5))
