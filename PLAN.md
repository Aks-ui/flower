# Jarvis: Plan

An always-listening voice assistant for macOS. The audio pipeline runs locally and Claude does the thinking.

## Phase 1 architecture

```
 ┌────────────┐  80 ms frames  ┌──────────────┐ fired ┌────────┐ ┌───────────────┐
 │ Microphone │ ─────────────▶ │  Wake word   │ ────▶ │ Chime  │▶│ SpeechRecorder│
 │ (Brio 100) │                │ openWakeWord │       └────────┘ │ webrtcvad, 10s│
 └────────────┘                └──────────────┘                  └──────┬────────┘
                                                                         │ int16 PCM
 ┌────────────┐   reply text   ┌──────────────┐  transcript  ┌──────────▼────────┐
 │ TTS (say,  │ ◀───────────── │    Brain     │ ◀─────────── │ STT faster-whisper│
 │  Daniel)   │                │ Haiku⇢Sonnet │              │ base.en int8 CPU  │
 └────────────┘                └──────┬───────┘              └───────────────────┘
                                      │ tool calls
                               ┌──────▼───────┐      ┌───────────────┐
                               │ ToolRegistry │      │  CostTracker  │ → logs/costs.jsonl
                               └──────────────┘      └───────────────┘
            every stage emits a state on the EventBus: idle / listening / transcribing / thinking / speaking
```

Privacy: audio never leaves the Mac. Wake word, VAD and STT all run on the device. Only the
transcribed text is sent to the Anthropic API, and only after the wake word fires.

## Layout

```
jarvis/
  __main__.py        python -m jarvis [--text] [--speak]
  config.py          typed config, loaded from config.yaml and .env
  bootstrap.py       builds each component from config (shared by main and the scripts)
  events.py          State enum and EventBus (hooks for barge-in, HUD and lights)
  app.py             VoiceAssistant: the wake → record → STT → brain → TTS loop
  audio/             devices.py, mic.py, wakeword.py, recorder.py, chime.py
  stt/               base.py (interface), whisper.py (faster-whisper)
  brain/             brain.py (tool loop and escalation), conversation.py (memory),
                     prompts.py (persona), costs.py (token and cost log)
  tools/             registry.py (decorator registry), macos.py (subprocess helpers),
                     apps.py, shortcuts.py, volume.py, clock.py
  tts/               base.py (interface), say.py (macOS say)
scripts/             test_mic, test_wakeword, test_transcribe, test_brain, test_tts, test_tools
tests/               unit tests that run without a Mac, a mic or an API key
config.yaml          models, thresholds, devices, voice and prices
```

## Key decisions

| Area | Choice | Why |
|---|---|---|
| Audio I/O | `sounddevice` (PortAudio) | Ships x86_64 macOS wheels and works with numpy. The Brio is picked by a name substring. |
| Wake word | openWakeWord `hey_jarvis`, **ONNX** runtime | tflite is Linux-only. onnxruntime 1.23 has Intel Mac wheels (macOS 13+). |
| End of speech | `webrtcvad` (20 ms frames) | Tiny and fast on CPU, with one tunable aggressiveness setting. The rule is: wait for speech, stop after 0.8 s of silence, never go past 10 s. |
| STT | faster-whisper `base.en`, int8, `beam_size=1` | CTranslate2 has x86_64 wheels, and greedy decoding is fastest for short commands. |
| Brain loop | Manual tool loop on the Messages API | Full control over escalation, logging and cost accounting, with no beta runner dependency. |
| Escalation | **Haiku calls an `escalate` tool** (recommended over a router) | A router adds a model call (latency and cost) to every request. With the tool, simple requests take one Haiku call, and only hard ones pay for Sonnet. When Haiku escalates, Jarvis says a filler line ("One moment, sir.") while Sonnet answers. |
| Effort | Haiku `low`, Sonnet `medium` | Short spoken replies. Effort is the latency lever and thinking stays adaptive. |
| Caching | `cache_control` breakpoint on the system block | Render order is tools → system, so one breakpoint caches both. The system prompt is frozen, so no timestamps go in it (`get_datetime` is a tool). |
| Memory | Last 10 turns, cleared after 3 min idle | Completed turns are stored without thinking blocks, so trimming old turns never invalidates replayed thinking. |
| Refusals | Sonnet uses server-side `fallbacks: "default"`. Haiku gets a polite spoken decline. | Haiku 5.5 has no server-side fallback. |
| TTS | `TextToSpeech` ABC → `MacSayTTS` (`say -v Daniel`) | `speak()` and `stop()` run as a subprocess, so barge-in can kill it later. ElevenLabs becomes a second class. |
| Tools | `ToolRegistry` with a `@registry.tool(...)` decorator and `strict: true` schemas | Adding a tool means one function in one file. |
| Costs | JSONL per request in `logs/costs.jsonl`, plus a running daily total | Uses the Haiku and Sonnet rates from `config.yaml`, with cache writes at ×1.25 and reads at ×0.1. |

## Hooks for later phases (designed in now, not built)

- **Phase 2 (launchd, barge-in, Stream Deck).** `python -m jarvis` is a single foreground process, so a LaunchAgent plist can just run it with `KeepAlive`. `TextToSpeech.stop()` and the `EventBus` SPEAKING state give barge-in its hook: run the wake detector during SPEAKING and call `tts.stop()`. The mic stays open in a callback thread. Push-to-talk calls the same `VoiceAssistant.handle_request()` that the wake word does.
- **Phase 3 (FastAPI).** `Brain.ask(text) -> Reply` doesn't depend on audio and is guarded by a lock, so a `POST /ask` endpoint just wraps it.
- **Phase 4 (HUD, Nanoleaf).** These subscribe to `EventBus` state changes. No changes to the core.

## Phase 1 milestones

1. Scaffold: config, events, package layout.
2. Tools registry and the six macOS tools.
3. Brain: tool loop, escalation, caching, memory, costs. Then text mode.
4. Audio: mic, wake word, recorder, chime. Then STT and TTS.
5. Voice loop, stage test scripts, unit tests, README (setup and permissions), BUILDLOG.
