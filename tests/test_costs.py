import json
from types import SimpleNamespace

import pytest

from jarvis.brain.costs import CostTracker, RequestUsage
from jarvis.config import CostConfig, PriceConfig


def usage(inp=0, out=0, read=0, write=0):
    return SimpleNamespace(
        input_tokens=inp, output_tokens=out,
        cache_read_input_tokens=read, cache_creation_input_tokens=write,
    )


@pytest.fixture
def config():
    return CostConfig(pricing={"claude-haiku-5-5": PriceConfig(input=0.10, output=0.50)})


def test_cost_includes_cache_multipliers(tmp_path, config):
    tracker = CostTracker(config, tmp_path / "costs.jsonl")
    request = RequestUsage()
    request.add("claude-haiku-5-5", usage(inp=1_000_000, out=1_000_000, read=1_000_000, write=1_000_000))
    cost = tracker.record(request)
    # 0.10 input + 0.50 output + 0.10*0.1 read + 0.10*1.25 write
    assert cost.usd == pytest.approx(0.10 + 0.50 + 0.01 + 0.125)


def test_daily_total_survives_restart(tmp_path, config):
    log_file = tmp_path / "costs.jsonl"
    first = CostTracker(config, log_file)
    request = RequestUsage()
    request.add("claude-haiku-5-5", usage(inp=1_000_000))
    first.record(request, request="hello")
    first.record(request, request="again")

    second = CostTracker(config, log_file)
    assert second.daily_total == pytest.approx(0.20)
    entry = json.loads(log_file.read_text().splitlines()[0])
    assert entry["request"] == "hello"
    assert entry["models"]["claude-haiku-5-5"]["input_tokens"] == 1_000_000


def test_unknown_model_costs_zero(tmp_path, config):
    tracker = CostTracker(config, tmp_path / "costs.jsonl")
    request = RequestUsage()
    request.add("mystery-model", usage(inp=500))
    assert tracker.record(request).usd == 0.0
