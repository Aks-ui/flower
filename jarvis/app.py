"""The voice loop: wake word → chime → record → transcribe → think → speak."""

from __future__ import annotations

import logging

from jarvis.audio.chime import play_chime
from jarvis.audio.mic import Microphone
from jarvis.audio.recorder import SpeechRecorder
from jarvis.audio.wakeword import WakeWordDetector
from jarvis.brain import Brain, BrainError
from jarvis.config import Config
from jarvis.events import EventBus, State
from jarvis.stt import SpeechToText
from jarvis.tts import TextToSpeech

log = logging.getLogger(__name__)


class VoiceAssistant:
    def __init__(
        self,
        config: Config,
        bus: EventBus,
        brain: Brain,
        tts: TextToSpeech,
        mic: Microphone,
        wake_word: WakeWordDetector,
        recorder: SpeechRecorder,
        stt: SpeechToText,
    ) -> None:
        self._config = config
        self._bus = bus
        self._brain = brain
        self._tts = tts
        self._mic = mic
        self._wake_word = wake_word
        self._recorder = recorder
        self._stt = stt

    def run(self) -> None:
        with self._mic:
            log.info("Ready. Say 'Hey Jarvis'.")
            while True:
                self._bus.emit(State.IDLE)
                self._wake_word.wait(self._mic)
                self.handle_request()

    def handle_request(self) -> None:
        """One listen-think-speak cycle. Phase 2's push-to-talk will call this directly."""
        try:
            self._bus.emit(State.LISTENING)
            if self._config.recording.chime:
                play_chime()
            self._mic.flush()  # drop the tail of the wake word and the chime itself
            audio = self._recorder.record(self._mic)
            if audio is None:
                return

            self._bus.emit(State.TRANSCRIBING)
            text = self._stt.transcribe(audio)
            if not text:
                return
            print(f"\nyou    › {text}")

            self._bus.emit(State.THINKING, text=text)
            try:
                reply = self._brain.ask(text)
                spoken = reply.text
                print(f"jarvis › {spoken}\n{reply.describe()}")
            except BrainError as exc:
                spoken = str(exc)
                print(f"jarvis › (error) {spoken}")

            self._bus.emit(State.SPEAKING, text=spoken)
            self._tts.speak(spoken)
        finally:
            # Jarvis's own voice is in the mic queue. Drop it so it can't trigger anything.
            self._mic.flush()
            self._wake_word.reset()
