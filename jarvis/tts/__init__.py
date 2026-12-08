from jarvis.config import TTSConfig
from jarvis.tts.base import TextToSpeech


def create_tts(config: TTSConfig) -> TextToSpeech:
    """Build the configured voice. To add ElevenLabs: write tts/elevenlabs.py and add a branch."""
    if config.engine == "say":
        from jarvis.tts.say import MacSayTTS

        return MacSayTTS(voice=config.voice, rate=config.rate)
    raise ValueError(f"Unknown TTS engine {config.engine!r}")


__all__ = ["TextToSpeech", "create_tts"]
