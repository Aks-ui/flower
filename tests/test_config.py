import pytest

from jarvis.config import DEFAULT_CONFIG_PATH, load_config


def test_shipped_config_loads():
    config = load_config(DEFAULT_CONFIG_PATH)
    assert config.brain.default_model == "claude-haiku-5-5"
    assert config.brain.model_config("claude-sonnet-5-5").refusal_fallback is True
    assert config.audio.block_size == 1280
    assert config.costs.pricing["claude-haiku-5-5"].input == 0.10


def test_typos_are_rejected(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("brain:\n  defualt_model: x\n")
    with pytest.raises(ValueError, match="defualt_model"):
        load_config(path)
