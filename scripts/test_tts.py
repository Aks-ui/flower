"""Stage 5: the voice.

    python scripts/test_tts.py
    python scripts/test_tts.py "Good evening, sir." --voice Daniel --rate 175

List installed voices with `say -v '?'`.
"""

import argparse

from jarvis.config import load_config
from jarvis.tts.say import MacSayTTS


def main() -> None:
    config = load_config()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("text", nargs="?", default="Good evening, sir. All systems are in order.")
    parser.add_argument("--voice", default=config.tts.voice)
    parser.add_argument("--rate", type=int, default=config.tts.rate)
    args = parser.parse_args()
    MacSayTTS(args.voice, args.rate).speak(args.text)


if __name__ == "__main__":
    main()
