# Jarvis

An always-listening voice assistant for macOS, with Claude as the brain.

Say **"Hey Jarvis"**, hear a chime, ask for something ("open Spotify", "turn it down a
bit", "what's the date?"), and a calm British butler answers in Daniel's voice.

- **Private by design.** The wake word, voice activity detection and speech-to-text all run
  on your Mac. Audio never leaves it. Only the transcribed text goes to Claude, and only
  after the wake word fires.
- **Cheap.** Claude Haiku 5.5 handles everyday requests and hands hard ones to Claude
  Sonnet 5.5 through an `escalate` tool. The system prompt and tools are prompt-cached,
  and every request's tokens and cost go to `logs/costs.jsonl`.
- **Built for Intel Macs.** Every dependency has x86_64 macOS wheels. It runs on the CPU
  of a 2019 i9.

See [PLAN.md](PLAN.md) for the architecture and [BUILDLOG.md](BUILDLOG.md) for progress.

## Setup

Requires macOS 13 or later (for the onnxruntime wheel) and Python 3.11 or 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env          # then put your ANTHROPIC_API_KEY in .env
```

The first run downloads the wake word model (about 2 MB, from GitHub) and Whisper
`base.en` (about 150 MB, from Hugging Face). Both are cached after that.

## macOS permissions

| Permission | Who needs it | How |
|---|---|---|
| **Microphone** | The app you run Jarvis from: **Terminal** (or iTerm) and/or **Visual Studio Code** | System Settings → Privacy & Security → Microphone. macOS asks the first time the mic opens. If it never asks and `test_mic.py` reads about -90 dBFS, run it once from Terminal.app, or reset with `tccutil reset Microphone com.microsoft.VSCode` and try again. |
| **Automation** | Only for Shortcuts that control other apps | `shortcuts run` and the volume commands need no Automation access. A shortcut that drives another app (Music, System Events, …) may ask the first time. Run each shortcut once by hand in the Shortcuts app and approve its prompts. Prompts raised from the terminal show up under System Settings → Privacy & Security → Automation → Terminal / Visual Studio Code. |
| Accessibility | Not needed in Phase 1 | |

In Phase 2, when Jarvis runs as a launchd agent, these permissions belong to the Python
binary instead of Terminal or VS Code, so they need granting again then.

## Running

```bash
python -m jarvis                  # voice mode: say "Hey Jarvis"
python -m jarvis --text           # type requests instead (no audio needed)
python -m jarvis --text --speak   # type, and hear the replies
```

In text mode, `reset` clears the conversation and `quit` exits. Each reply prints the tools
it called, the model that answered and the cost, plus a running total for the day:

```
jarvis › Volume's at forty percent, sir.
  ✓ set_volume({'level': 40}) → Volume set to 40%.
  [claude-haiku-5-5] claude-haiku-5-5: in 38 (+1,102 cached, 0 written) out 61 [2 calls] | $0.00006 | today $0.0041
```

## Testing each stage on its own

| Stage | Command | What to look for |
|---|---|---|
| Mic | `python scripts/test_mic.py --list` then `python scripts/test_mic.py --save me.wav` | Speech at about -30 to -15 dBFS, the Brio picked |
| Wake word | `python scripts/test_wakeword.py` | Scores above 0.5 on "Hey Jarvis", near 0 otherwise |
| Speech-to-text | `python scripts/test_transcribe.py me.wav` or `--record` | Accurate text in well under a second |
| Brain | `python scripts/test_brain.py "set volume to 30" "and turn it up"` | Tool calls, follow-ups and costs |
| Voice | `python scripts/test_tts.py "Good evening, sir."` | Daniel, at a comfortable rate |
| Tools | `python scripts/test_tools.py set_volume level=30` | Runs a tool with no model involved |

Unit tests (no Mac, mic or API key needed): `pytest`.

## Tuning (config.yaml)

- **False wake-ups**: raise `wake_word.threshold`. **Missed wake-ups**: lower it.
- **Cuts you off mid-sentence**: raise `recording.end_silence_ms`.
- **Picks up background noise**: raise `recording.vad_aggressiveness` (0 to 3).
- **Brio won't open at 16 kHz**: set `audio.capture_rate: 48000` and Jarvis resamples.
- **Models, effort, memory length, idle reset, voice and prices**: all under `brain`, `tts` and `costs`.

## Adding a tool

Add a function to a module in `jarvis/tools/` (or a new module listed in
`jarvis/tools/__init__.py`):

```python
def register(registry: ToolRegistry) -> None:
    @registry.tool(
        description="Lock the screen.",
    )
    def lock_screen() -> str:
        run(["pmset", "displaysleepnow"])
        return "Screen locked."
```

Parameters go in `params={"name": {"type": "string", "description": "..."}}` and become a
strict JSON schema. Raise `ToolError("...")` to tell Claude something went wrong.

## Layout

```
jarvis/
  __main__.py   entry point (voice / --text)      app.py      the voice loop
  config.py     typed config from YAML and .env   events.py   state bus (for HUD, lights, barge-in)
  bootstrap.py  builds components from config
  audio/        mic, wake word, VAD recorder, chime
  stt/          speech-to-text interface + faster-whisper
  brain/        Claude tool loop, escalation, memory, persona, cost tracking
  tools/        tool registry + macOS tools (apps, shortcuts, volume, clock)
  tts/          text-to-speech interface + macOS say
scripts/        one test script per stage
tests/          unit tests
```

## Roadmap

- **Phase 2**: launchd agent (always on, restarts on crash), barge-in ("Jarvis" interrupts
  speech), Stream Deck push-to-talk and mute.
- **Phase 3**: local FastAPI endpoint, so an iPhone Shortcut or the Action Button can talk to the brain.
- **Phase 4**: on-screen HUD and Nanoleaf reactions to listening, thinking and speaking.
