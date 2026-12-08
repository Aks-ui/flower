"""Token and cost accounting. Writes one JSON line per request and keeps a daily total."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from jarvis.config import CostConfig, PriceConfig

log = logging.getLogger(__name__)


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    api_calls: int = 0

    def add(self, usage: Any) -> None:
        """Add an SDK `response.usage` object."""
        self.input_tokens += usage.input_tokens or 0
        self.output_tokens += usage.output_tokens or 0
        self.cache_write_tokens += getattr(usage, "cache_creation_input_tokens", 0) or 0
        self.cache_read_tokens += getattr(usage, "cache_read_input_tokens", 0) or 0
        self.api_calls += 1


@dataclass
class RequestUsage:
    """Usage for one user request. It can span several API calls and models (escalation)."""

    by_model: dict[str, TokenUsage] = field(default_factory=dict)

    def add(self, model: str, usage: Any) -> None:
        self.by_model.setdefault(model, TokenUsage()).add(usage)


@dataclass(frozen=True)
class RequestCost:
    usd: float
    daily_total_usd: float
    usage: RequestUsage

    def summary(self) -> str:
        parts = []
        for model, u in self.usage.by_model.items():
            parts.append(
                f"{model}: in {u.input_tokens:,} (+{u.cache_read_tokens:,} cached, "
                f"{u.cache_write_tokens:,} written) out {u.output_tokens:,} "
                f"[{u.api_calls} call{'s' if u.api_calls != 1 else ''}]"
            )
        return f"{' | '.join(parts)} | ${self.usd:.5f} | today ${self.daily_total_usd:.4f}"


class CostTracker:
    def __init__(self, config: CostConfig, log_path: Path) -> None:
        self._config = config
        self._log_path = log_path
        self._day = date.today()
        self._daily_total = self._load_daily_total(self._day)

    @property
    def daily_total(self) -> float:
        return self._daily_total

    def cost_of(self, model: str, usage: TokenUsage) -> float:
        price = self._price(model)
        if price is None:
            return 0.0
        per_token_in = price.input / 1_000_000
        return (
            usage.input_tokens * per_token_in
            + usage.cache_write_tokens * per_token_in * self._config.cache_write_multiplier
            + usage.cache_read_tokens * per_token_in * self._config.cache_read_multiplier
            + usage.output_tokens * price.output / 1_000_000
        )

    def record(self, usage: RequestUsage, request: str = "", escalated: bool = False) -> RequestCost:
        today = date.today()
        if today != self._day:  # rolled past midnight
            self._day, self._daily_total = today, 0.0
        usd = sum(self.cost_of(model, u) for model, u in usage.by_model.items())
        self._daily_total += usd
        self._append({
            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
            "request": request[:200],
            "escalated": escalated,
            "usd": round(usd, 8),
            "models": {model: asdict(u) for model, u in usage.by_model.items()},
        })
        return RequestCost(usd=usd, daily_total_usd=self._daily_total, usage=usage)

    def _price(self, model: str) -> PriceConfig | None:
        price = self._config.pricing.get(model)
        if price is None:
            log.warning("No price configured for %s; logging its cost as $0", model)
        return price

    def _append(self, entry: dict[str, Any]) -> None:
        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except OSError:
            log.exception("Couldn't write cost log %s", self._log_path)

    def _load_daily_total(self, day: date) -> float:
        if not self._log_path.exists():
            return 0.0
        total = 0.0
        prefix = day.isoformat()
        with self._log_path.open(encoding="utf-8") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if str(entry.get("ts", "")).startswith(prefix):
                    total += float(entry.get("usd", 0.0))
        return total
