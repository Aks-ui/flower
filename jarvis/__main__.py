"""Entry point.

    python -m jarvis                 # voice mode (wake word "Hey Jarvis")
    python -m jarvis --text          # type instead of speaking
    python -m jarvis --text --speak  # type, and hear replies
"""

from __future__ import annotations

import argparse
import logging

from jarvis.bootstrap import (
    build_brain,
    build_microphone,
    build_recorder,
    build_stt,
    build_wake_word,
    setup_logging,
)
from jarvis.brain import BrainError
from jarvis.config import Config, load_config
from jarvis.events import EventBus
from jarvis.tts import TextToSpeech, create_tts

log = logging.getLogger("jarvis")


def escalation_filler(config: Config, tts: TextToSpeech | None):
    """Say something while the bigger model thinks, so silence doesn't feel like a hang."""
    line = f"One moment, {config.persona.address_user_as}."

    def on_escalate(reason: str) -> None:
        print(f"  … escalating ({reason})")
        if tts is not None:
            tts.speak(line, wait=False)

    return on_escalate


def run_text_mode(config: Config, speak: bool) -> None:
    tts = create_tts(config.tts) if speak else None
    brain = build_brain(config, on_escalate=escalation_filler(config, tts))
    print("Jarvis text mode. Type a request ('reset' clears memory, 'quit' exits).")
    while True:
        try:
            text = input("\nyou    › ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if text.lower() in {"quit", "exit"}:
            return
        if text.lower() == "reset":
            brain.reset()
            print("(memory cleared)")
            continue
        if not text:
            continue
        try:
            reply = brain.ask(text)
        except BrainError as exc:
            print(f"jarvis › (error) {exc}")
            continue
        print(f"jarvis › {reply.text}\n{reply.describe()}")
        if tts is not None:
            tts.speak(reply.text)


def run_voice_mode(config: Config) -> None:
    from jarvis.app import VoiceAssistant

    bus = EventBus()
    bus.subscribe(lambda event: log.debug("state → %s", event.state.value))
    tts = create_tts(config.tts)
    log.info("Loading models…")
    assistant = VoiceAssistant(
        config=config,
        bus=bus,
        brain=build_brain(config, on_escalate=escalation_filler(config, tts)),
        tts=tts,
        mic=build_microphone(config),
        wake_word=build_wake_word(config),
        recorder=build_recorder(config),
        stt=build_stt(config),
    )
    try:
        assistant.run()
    except KeyboardInterrupt:
        print("\nGoodbye.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="jarvis", description="An always-listening voice assistant.")
    parser.add_argument("--text", action="store_true", help="type requests instead of speaking")
    parser.add_argument("--speak", action="store_true", help="with --text, also speak replies")
    parser.add_argument("--config", help="path to config.yaml")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    args = parser.parse_args(argv)

    setup_logging(args.verbose)
    config = load_config(args.config)
    if args.text:
        run_text_mode(config, speak=args.speak)
    else:
        run_voice_mode(config)


if __name__ == "__main__":
    main()
