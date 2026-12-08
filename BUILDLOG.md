# Build log

Short notes on each milestone, newest last.

## 2026-12-08: Plan

Jarvis is an always-listening assistant for a 2019 Intel MacBook Pro, with Claude as the brain.
Before writing code, I checked that every library has Intel Mac wheels. openWakeWord has to
run on ONNX, because tflite is Linux-only. onnxruntime 1.23 is the last release with x86_64
macOS wheels, and CTranslate2 (behind faster-whisper) still ships them. The plan is in PLAN.md.

The biggest design call was how to escalate from Haiku to Sonnet. A router would add a model
call to every request. Instead, Haiku gets an `escalate` tool. Simple requests cost one Haiku
call, and only the hard ones pay for Sonnet. While Sonnet thinks, Jarvis says "One moment, sir."

## 2026-12-08: Tools registry

Each tool is a decorated function that returns a sentence. The registry turns its parameters
into a strict JSON schema, and a raised `ToolError` becomes an `is_error` result Claude can
explain out loud. Phase 1 ships six tools: open_app, list_shortcuts, run_shortcut, get_volume,
set_volume and get_datetime. Every command runs as an argument list, never through a shell,
so a misheard app name can't inject anything.

## 2026-12-08: The brain

This is a manual tool loop on the Messages API, with the persona of a calm, concise British
butler. Three details matter:
- **Prompt caching.** One cache breakpoint on the system prompt covers the tools too, because
  tools render first. The prompt never changes, so the time comes from a tool and doesn't sit
  in the prompt.
- **Memory.** It keeps the last 10 turns, tool calls included, so "and turn it up" works, and
  it forgets after 3 minutes idle. Thinking blocks are removed from stored turns, because
  trimming old turns changes the prefix those blocks were signed against.
- **Costs.** Every request appends a JSON line with tokens per model and its dollar cost, and
  the console prints a running daily total.

Text mode (`python -m jarvis --text`) drives the same brain without any audio.

## 2026-12-08: Ears and voice

- **Mic.** One sounddevice stream stays open and feeds 80 ms blocks into a bounded queue.
  When Jarvis is busy, the oldest audio is dropped, so the queue can't fill up or replay
  stale sound.
- **Wake word.** openWakeWord `hey_jarvis` takes about 2 ms of CPU per 80 ms frame.
- **Recording.** webrtcvad on 20 ms frames, with 300 ms of pre-roll so the first syllable
  survives. Recording stops after 0.8 s of silence, or at 10 s.
- **Speech-to-text.** faster-whisper `base.en`, int8, greedy decoding.
- **Voice.** `say -v Daniel`, behind a `TextToSpeech` interface with `stop()`, ready for
  barge-in and ElevenLabs.

## 2026-12-08: Phase 1 assembled

The full loop runs: wake word → chime → record → transcribe → think → speak. Each stage has
its own test script in `scripts/`, and 24 unit tests cover the brain loop, escalation, memory,
costs, tools and the recorder without a Mac or an API key. An event bus publishes idle,
listening, transcribing, thinking and speaking states, which is where the HUD, lights and
barge-in will plug in later.

Next: first live run on the Mac, tuning the wake threshold and silence timeout for the Brio
in a real room, then Phase 2.
