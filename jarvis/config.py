"""Typed configuration loaded from config.yaml (settings) and .env (secrets)."""

from __future__ import annotations

import dataclasses
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"


@dataclass
class PersonaConfig:
    name: str = "Jarvis"
    address_user_as: str = "sir"


@dataclass
class AudioConfig:
    input_device: str | None = None
    sample_rate: int = 16000
    capture_rate: int | None = None
    block_ms: int = 80

    @property
    def block_size(self) -> int:
        return self.sample_rate * self.block_ms // 1000


@dataclass
class WakeWordConfig:
    model: str = "hey_jarvis"
    threshold: float = 0.5


@dataclass
class RecordingConfig:
    max_seconds: float = 10.0
    start_timeout_s: float = 4.0
    end_silence_ms: int = 800
    min_speech_ms: int = 250
    vad_aggressiveness: int = 2
    chime: bool = True


@dataclass
class STTConfig:
    model: str = "base.en"
    device: str = "cpu"
    compute_type: str = "int8"
    beam_size: int = 1
    cpu_threads: int = 4


@dataclass
class ModelConfig:
    max_tokens: int = 2048
    effort: str = "low"
    refusal_fallback: bool = False


@dataclass
class BrainConfig:
    default_model: str = "claude-haiku-5-5"
    escalation_model: str = "claude-sonnet-5-5"
    models: dict[str, ModelConfig] = field(default_factory=dict)
    max_tool_rounds: int = 6
    history_turns: int = 10
    idle_reset_s: float = 180.0

    def model_config(self, model: str) -> ModelConfig:
        return self.models.get(model, ModelConfig())


@dataclass
class TTSConfig:
    engine: str = "say"
    voice: str = "Daniel"
    rate: int | None = None


@dataclass
class PriceConfig:
    input: float
    output: float


@dataclass
class CostConfig:
    log_file: str = "logs/costs.jsonl"
    pricing: dict[str, PriceConfig] = field(default_factory=dict)
    cache_write_multiplier: float = 1.25
    cache_read_multiplier: float = 0.10


@dataclass
class Config:
    persona: PersonaConfig = field(default_factory=PersonaConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    wake_word: WakeWordConfig = field(default_factory=WakeWordConfig)
    recording: RecordingConfig = field(default_factory=RecordingConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    brain: BrainConfig = field(default_factory=BrainConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    costs: CostConfig = field(default_factory=CostConfig)
    root: Path = PROJECT_ROOT

    def resolve(self, relative: str) -> Path:
        """Resolve a path from the config relative to the project root."""
        path = Path(relative).expanduser()
        return path if path.is_absolute() else self.root / path


def load_config(path: str | Path | None = None) -> Config:
    """Load config.yaml and the .env file next to it (for ANTHROPIC_API_KEY)."""
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    load_dotenv(config_path.parent / ".env")
    data = yaml.safe_load(config_path.read_text()) or {}
    config = _build(Config, data, "config")
    config.root = config_path.parent.resolve()
    return config


def _build(cls: type, data: Any, where: str) -> Any:
    """Recursively build a dataclass from a dict, rejecting unknown keys (catches typos)."""
    if not isinstance(data, dict):
        raise TypeError(f"{where}: expected a mapping, got {type(data).__name__}")
    hints = typing.get_type_hints(cls)
    known = {f.name for f in dataclasses.fields(cls) if f.init}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"{where}: unknown key(s) {sorted(unknown)}")
    kwargs = {key: _convert(hints[key], value, f"{where}.{key}") for key, value in data.items()}
    return cls(**kwargs)


def _convert(hint: Any, value: Any, where: str) -> Any:
    if dataclasses.is_dataclass(hint):
        return _build(hint, value, where)
    if typing.get_origin(hint) is dict:
        _, value_type = typing.get_args(hint)
        if dataclasses.is_dataclass(value_type):
            return {k: _build(value_type, v, f"{where}.{k}") for k, v in (value or {}).items()}
    return value
