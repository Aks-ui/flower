"""Text-to-speech with the built-in macOS `say` command."""

from __future__ import annotations

import subprocess
import threading

from jarvis.tts.base import TextToSpeech


class MacSayTTS(TextToSpeech):
    def __init__(self, voice: str = "Daniel", rate: int | None = None) -> None:
        self._voice = voice
        self._rate = rate
        self._process: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()

    def speak(self, text: str, wait: bool = True) -> None:
        if not text.strip():
            return
        self.wait()
        args = ["say", "-v", self._voice]
        if self._rate:
            args += ["-r", str(self._rate)]
        # "--" so a reply starting with "-" isn't read as an option.
        with self._lock:
            self._process = subprocess.Popen([*args, "--", text])
        if wait:
            self.wait()

    def wait(self) -> None:
        process = self._process
        if process is not None:
            process.wait()

    def stop(self) -> None:
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                self._process.terminate()

    @property
    def is_speaking(self) -> bool:
        return self._process is not None and self._process.poll() is None
