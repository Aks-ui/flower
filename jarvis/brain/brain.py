"""The brain: Claude with a tool-use loop, an escalation path, memory and cost tracking.

Flow for one request:
  1. The default model (Haiku) runs with the Mac tools plus an `escalate` tool.
  2. If Haiku calls `escalate`, its partial work is discarded and the request is re-run
     on the escalation model (Sonnet), which gets the Mac tools only.
  3. The finished turn goes into conversation memory and the cost is logged.

Brain doesn't depend on audio, so the text mode, the test script and a future HTTP API
all drive it the same way: `brain.ask("what time is it?")`.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import anthropic

from jarvis.brain.conversation import Conversation, Message
from jarvis.brain.costs import CostTracker, RequestCost, RequestUsage
from jarvis.brain.prompts import ESCALATE_TOOL, ESCALATE_TOOL_NAME, build_system_prompt
from jarvis.config import BrainConfig, PersonaConfig
from jarvis.tools import ToolRegistry

log = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"
REFUSAL_REPLY = "I'm afraid I can't help with that one."
TOO_MANY_STEPS_REPLY = "That's taking more steps than I'd like. Shall we try it another way?"
EMPTY_REPLY = "Done."


class BrainError(Exception):
    """A failure worth saying out loud. str(error) is a speakable sentence."""


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]
    result: str
    is_error: bool


@dataclass(frozen=True)
class Reply:
    text: str
    model: str
    escalated: bool
    tool_calls: list[ToolCall]
    cost: RequestCost

    def describe(self) -> str:
        """A console summary: tool calls, model and cost."""
        lines = []
        for call in self.tool_calls:
            marker = "✗" if call.is_error else "✓"
            lines.append(f"  {marker} {call.name}({call.arguments}) → {call.result}")
        model = f"{self.model} (escalated)" if self.escalated else self.model
        lines.append(f"  [{model}] {self.cost.summary()}")
        return "\n".join(lines)


@dataclass
class _Run:
    """The outcome of running one model on one request."""

    text: str = ""
    model: str = ""
    messages: list[Message] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    escalate_reason: str | None = None


class Brain:
    def __init__(
        self,
        config: BrainConfig,
        persona: PersonaConfig,
        tools: ToolRegistry,
        costs: CostTracker,
        client: Any | None = None,
        on_escalate: Callable[[str], None] | None = None,
    ) -> None:
        self._config = config
        self._tools = tools
        self._costs = costs
        self._client = client if client is not None else anthropic.Anthropic()
        self._on_escalate = on_escalate
        self._lock = threading.Lock()  # one request at a time (voice, text, future HTTP)
        self.conversation = Conversation(config.history_turns, config.idle_reset_s)

        # Built once and never changed, so they stay byte-identical and cacheable.
        # The cache breakpoint on the system block covers the tools too (tools render first).
        self._requests = {
            True: self._static_request(persona, can_escalate=True),
            False: self._static_request(persona, can_escalate=False),
        }

    def _static_request(self, persona: PersonaConfig, can_escalate: bool) -> dict[str, Any]:
        tools = self._tools.definitions() + ([ESCALATE_TOOL] if can_escalate else [])
        system = [{
            "type": "text",
            "text": build_system_prompt(persona, can_escalate),
            "cache_control": {"type": "ephemeral"},
        }]
        return {"system": system, "tools": tools}

    def reset(self) -> None:
        with self._lock:
            self.conversation.clear()

    def ask(self, text: str) -> Reply:
        """Answer one user request. Raises BrainError if the API can't be reached."""
        with self._lock:
            if self.conversation.reset_if_stale():
                log.info("Conversation idle for a while; starting fresh")

            usage = RequestUsage()
            run = self._run(self._config.default_model, text, usage, can_escalate=True)
            escalated = run.escalate_reason is not None
            if escalated:
                log.info("Escalating to %s: %s", self._config.escalation_model, run.escalate_reason)
                if self._on_escalate:
                    self._on_escalate(run.escalate_reason or "")
                run = self._run(self._config.escalation_model, text, usage, can_escalate=False)

            self.conversation.add_turn(run.messages)
            cost = self._costs.record(usage, request=text, escalated=escalated)
            return Reply(run.text, run.model, escalated, run.tool_calls, cost)

    def _run(self, model: str, text: str, usage: RequestUsage, can_escalate: bool) -> _Run:
        history = self.conversation.history()
        turn: list[Message] = [{"role": "user", "content": text}]
        run = _Run(model=model, messages=turn)

        for _ in range(self._config.max_tool_rounds):
            response = self._create(model, history + turn, can_escalate)
            usage.add(response.model, response.usage)
            run.model = response.model

            if response.stop_reason == "refusal":
                log.warning("Refused by %s: %s", response.model, response.stop_details)
                run.text = REFUSAL_REPLY
                turn.append({"role": "assistant", "content": REFUSAL_REPLY})
                return run

            turn.append({"role": "assistant", "content": response.content})
            tool_uses = [b for b in response.content if b.type == "tool_use"]
            if response.stop_reason != "tool_use" or not tool_uses:
                run.text = _text_of(response.content) or EMPTY_REPLY
                if response.stop_reason == "max_tokens":
                    log.warning("%s hit max_tokens; reply may be cut short", model)
                return run

            escalation = next((b for b in tool_uses if b.name == ESCALATE_TOOL_NAME), None)
            if escalation is not None:
                run.escalate_reason = str(escalation.input.get("reason", ""))
                return run

            turn.append({"role": "user", "content": self._execute(tool_uses, run)})

        log.warning("Gave up after %d tool rounds", self._config.max_tool_rounds)
        run.text = TOO_MANY_STEPS_REPLY
        turn.append({"role": "assistant", "content": TOO_MANY_STEPS_REPLY})
        return run

    def _execute(self, tool_uses: list[Any], run: _Run) -> list[dict[str, Any]]:
        """Run every tool call in the turn. All results go back in one user message."""
        results = []
        for block in tool_uses:
            result = self._tools.execute(block.name, dict(block.input))
            log.info("tool %s(%s) -> %s", block.name, block.input, result.content)
            run.tool_calls.append(ToolCall(block.name, dict(block.input), result.content, result.is_error))
            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result.content,
                "is_error": result.is_error,
            })
        return results

    def _create(self, model: str, messages: list[Message], can_escalate: bool) -> Any:
        model_config = self._config.model_config(model)
        params: dict[str, Any] = {
            **self._requests[can_escalate],
            "model": model,
            "max_tokens": model_config.max_tokens,
            "output_config": {"effort": model_config.effort},
            "messages": messages,
        }
        if model_config.refusal_fallback:
            # If the model declines, the API retries on a suitable fallback model in the same call.
            params["betas"] = [FALLBACK_BETA]
            params["fallbacks"] = "default"
        try:
            return self._client.beta.messages.create(**params)
        except anthropic.AuthenticationError as exc:
            raise BrainError("My API key isn't working. Please check the .env file.") from exc
        except anthropic.PermissionDeniedError as exc:
            raise BrainError("The API key doesn't have access to that model.") from exc
        except anthropic.NotFoundError as exc:
            raise BrainError(f"The model {model} wasn't found. Please check config.yaml.") from exc
        except anthropic.RateLimitError as exc:
            raise BrainError("I'm being rate limited. Give me a moment and try again.") from exc
        except anthropic.APIStatusError as exc:
            log.error("API error %s: %s", exc.status_code, exc.message)
            raise BrainError("Something went wrong on Anthropic's side. Please try again.") from exc
        except anthropic.APIConnectionError as exc:
            raise BrainError("I can't reach the internet at the moment.") from exc


def _text_of(content: list[Any]) -> str:
    return " ".join(b.text.strip() for b in content if b.type == "text" and b.text.strip())
