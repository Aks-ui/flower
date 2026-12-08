"""Stage 3: speech-to-text on its own.

    python scripts/test_transcribe.py me.wav     # transcribe a file (any format ffmpeg reads)
    python scripts/test_transcribe.py --record   # chime, record one request with VAD, transcribe

--record also exercises the recorder's end-of-speech detection, so it's the way to tune
recording.end_silence_ms and vad_aggressiveness.
"""

import argparse
import time

from jarvis.bootstrap import build_microphone, build_recorder, build_stt, setup_logging
from jarvis.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", nargs="?", help="audio file to transcribe")
    parser.add_argument("--record", action="store_true", help="record from the mic instead")
    args = parser.parse_args()
    if not args.file and not args.record:
        parser.error("give a file or --record")

    setup_logging()
    config = load_config()
    stt = build_stt(config)

    if args.record:
        from jarvis.audio.chime import play_chime

        recorder = build_recorder(config)
        with build_microphone(config) as mic:
            play_chime()
            mic.flush()
            print("Speak now…")
            audio = recorder.record(mic)
        if audio is None:
            print("Heard nothing.")
            return
        source = audio
    else:
        source = args.file

    started = time.perf_counter()
    text = stt.transcribe(source)
    print(f"\n{text!r}\n({time.perf_counter() - started:.2f}s)")


if __name__ == "__main__":
    main()
