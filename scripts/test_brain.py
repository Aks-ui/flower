"""Stage 4: Claude, the tools, escalation and costs, without any audio.

    python scripts/test_brain.py "what time is it?"
    python scripts/test_brain.py "set the volume to 30" "and turn it up a bit"   # follow-up
    python scripts/test_brain.py "plan a three-day trip to Edinburgh"           # should escalate

Each argument is sent in order within one conversation. Run it twice within five minutes
and cache reads should appear in the cost line (the cache lasts five minutes).
For an interactive session use `python -m jarvis --text`.
"""

import argparse

from jarvis.bootstrap import build_brain, setup_logging
from jarvis.brain import BrainError
from jarvis.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("requests", nargs="+", help="one or more requests, sent in order")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    setup_logging(args.verbose)
    brain = build_brain(load_config(), on_escalate=lambda reason: print(f"  … escalating ({reason})"))
    for request in args.requests:
        print(f"\nyou    › {request}")
        try:
            reply = brain.ask(request)
        except BrainError as exc:
            print(f"jarvis › (error) {exc}")
            return
        print(f"jarvis › {reply.text}\n{reply.describe()}")


if __name__ == "__main__":
    main()
