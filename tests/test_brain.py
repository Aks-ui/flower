import pytest

from jarvis.brain import Brain, CostTracker
from jarvis.brain.brain import FALLBACK_BETA, REFUSAL_REPLY
from jarvis.config import BrainConfig, CostConfig, ModelConfig, PersonaConfig, PriceConfig
from jarvis.tools import ToolRegistry
from tests.fakes import FakeClient, response, text, thinking, tool_use

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"


@pytest.fixture
def registry():
    registry = ToolRegistry()
    state = {"volume": 30}

    @registry.tool(description="Get volume.")
    def get_volume() -> str:
        return f"Volume is {state['volume']}%."

    @registry.tool(description="Set volume.", params={"level": {"type": "integer"}})
    def set_volume(level: int) -> str:
        state["volume"] = level
        return f"Volume set to {level}%."

    return registry


def make_brain(registry, tmp_path, *responses, on_escalate=None):
    config = BrainConfig(
        default_model=HAIKU,
        escalation_model=SONNET,
        models={
            HAIKU: ModelConfig(max_tokens=2048, effort="low"),
            SONNET: ModelConfig(max_tokens=4096, effort="medium", refusal_fallback=True),
        },
    )
    costs = CostTracker(
        CostConfig(pricing={HAIKU: PriceConfig(0.10, 0.50), SONNET: PriceConfig(2.0, 10.0)}),
        tmp_path / "costs.jsonl",
    )
    client = FakeClient(*responses)
    brain = Brain(config, PersonaConfig(), registry, costs, client=client, on_escalate=on_escalate)
    return brain, client


def test_plain_answer(registry, tmp_path):
    brain, client = make_brain(registry, tmp_path, response(thinking(), text("Good evening, sir.")))
    reply = brain.ask("hello")
    assert reply.text == "Good evening, sir."
    assert reply.model == HAIKU and not reply.escalated
    request = client.requests[0]
    assert request["output_config"] == {"effort": "low"}
    assert "fallbacks" not in request  # Haiku has no server-side fallback


def test_system_prompt_and_tools_are_cached_and_stable(registry, tmp_path):
    brain, client = make_brain(
        registry, tmp_path, response(text("One.")), response(text("Two."))
    )
    brain.ask("one")
    brain.ask("two")
    first, second = client.requests
    assert first["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert first["system"] == second["system"]
    assert first["tools"] == second["tools"]
    assert [t["name"] for t in first["tools"]] == ["get_volume", "set_volume", "escalate"]


def test_tool_loop_and_follow_up_memory(registry, tmp_path):
    brain, client = make_brain(
        registry,
        tmp_path,
        response(tool_use("set_volume", level=40), stop_reason="tool_use"),
        response(text("Volume's at forty percent, sir.")),
        response(tool_use("set_volume", "toolu_2", level=50), stop_reason="tool_use"),
        response(text("Fifty it is.")),
    )
    reply = brain.ask("set the volume to 40")
    assert [c.name for c in reply.tool_calls] == ["set_volume"]
    assert reply.cost.usage.by_model[HAIKU].api_calls == 2

    # The tool result is sent back in a single user message.
    tool_results = client.requests[1]["messages"][-1]
    assert tool_results["role"] == "user"
    assert tool_results["content"][0]["tool_use_id"] == "toolu_1"

    brain.ask("and turn it up")
    follow_up = client.requests[2]["messages"]
    # History holds the whole previous turn, including the tool call, as plain dicts.
    assert follow_up[0] == {"role": "user", "content": "set the volume to 40"}
    assert follow_up[1]["content"][0]["type"] == "tool_use"
    assert follow_up[-1] == {"role": "user", "content": "and turn it up"}


def test_thinking_blocks_are_not_kept_in_history(registry, tmp_path):
    brain, client = make_brain(
        registry, tmp_path, response(thinking(), text("Hello.")), response(text("Again."))
    )
    brain.ask("hi")
    brain.ask("again")
    history = client.requests[1]["messages"]
    assert history[1] == {"role": "assistant", "content": [{"type": "text", "text": "Hello."}]}


def test_escalation_reruns_on_sonnet_with_fallbacks(registry, tmp_path):
    reasons = []
    brain, client = make_brain(
        registry,
        tmp_path,
        response(tool_use("escalate", reason="trip planning"), stop_reason="tool_use"),
        response(text("Day one: the castle."), model=SONNET),
        on_escalate=reasons.append,
    )
    reply = brain.ask("plan me a three day trip to Edinburgh")
    assert reply.escalated and reply.model == SONNET
    assert reasons == ["trip planning"]

    sonnet_request = client.requests[1]
    assert sonnet_request["model"] == SONNET
    assert sonnet_request["fallbacks"] == "default"
    assert sonnet_request["betas"] == [FALLBACK_BETA]
    assert "escalate" not in [t["name"] for t in sonnet_request["tools"]]
    # Haiku's escalate call isn't replayed to Sonnet.
    assert sonnet_request["messages"] == [
        {"role": "user", "content": "plan me a three day trip to Edinburgh"}
    ]
    assert set(reply.cost.usage.by_model) == {HAIKU, SONNET}


def test_refusal_gives_a_spoken_decline(registry, tmp_path):
    brain, _ = make_brain(registry, tmp_path, response(stop_reason="refusal"))
    assert brain.ask("something dodgy").text == REFUSAL_REPLY


def test_unknown_tool_is_reported_as_error(registry, tmp_path):
    brain, client = make_brain(
        registry,
        tmp_path,
        response(tool_use("launch_rockets"), stop_reason="tool_use"),
        response(text("I can't do that, sir.")),
    )
    reply = brain.ask("launch the rockets")
    assert reply.tool_calls[0].is_error
    assert client.requests[1]["messages"][-1]["content"][0]["is_error"] is True
