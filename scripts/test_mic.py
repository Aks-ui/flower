"""Stage 1: is the mic working, and is it the right one?

    python scripts/test_mic.py --list            # show audio devices
    python scripts/test_mic.py                   # live level meter for 10 s
    python scripts/test_mic.py --save me.wav     # also save the audio (for test_transcribe)

Speaking normally should read around -30 to -15 dBFS. A meter stuck near -90 means
the wrong device, or Terminal/VS Code lacks Microphone permission.
"""

import argparse
import time
import wave

import numpy as np

from jarvis.audio.devices import list_devices
from jarvis.audio.mic import rms_dbfs
from jarvis.bootstrap import build_microphone, setup_logging
from jarvis.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="list audio devices and exit")
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--save", help="write the captured audio to this .wav file")
    args = parser.parse_args()

    if args.list:
        print(list_devices())
        return

    setup_logging()
    config = load_config()
    mic = build_microphone(config)
    blocks = []
    print(f"Listening for {args.seconds:.0f}s. Talk, then go quiet…\n")
    with mic:
        deadline = time.monotonic() + args.seconds
        while time.monotonic() < deadline:
            block = mic.read()
            blocks.append(block)
            db = rms_dbfs(block)
            bar = "█" * max(0, int((db + 70) / 1.5))
            print(f"\r{db:6.1f} dBFS {bar:<47}", end="", flush=True)
    print()

    if args.save:
        with wave.open(args.save, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(config.audio.sample_rate)
            f.writeframes(np.concatenate(blocks).tobytes())
        print(f"Saved {args.save}")


if __name__ == "__main__":
    main()
