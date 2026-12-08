"""Stage 2: does 'Hey Jarvis' fire reliably, and not on everything else?

    python scripts/test_wakeword.py

Prints live scores and chimes on each detection. Use it to tune wake_word.threshold in
config.yaml: say the phrase from across the room, then talk normally and watch for
false triggers.
"""

from jarvis.audio.chime import play_chime
from jarvis.bootstrap import build_microphone, build_wake_word, setup_logging
from jarvis.config import load_config


def main() -> None:
    setup_logging()
    config = load_config()
    detector = build_wake_word(config)
    mic = build_microphone(config)
    threshold = config.wake_word.threshold
    print(f"Say 'Hey Jarvis' (threshold {threshold}). Ctrl+C to stop.\n")
    try:
        with mic:
            while True:
                score = detector.score(mic.read())
                bar = "█" * int(score * 40)
                print(f"\r{score:5.2f} {bar:<40}", end="", flush=True)
                if score >= threshold:
                    print(f"\r{score:5.2f} DETECTED{' ' * 40}")
                    play_chime()
                    mic.flush()
                    detector.reset()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
