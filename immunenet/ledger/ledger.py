"""Cost ledger: tokens, latency, calls, rate-limit wait per run/agent/component/config + hard budgets.

Actual spend is $0 (free tier). `would_cost_usd` uses list prices per 1M tokens (input, output).
PRICES are estimates copied from provider pricing pages for the closest listed model; see docs/CITATIONS.md.
"""
from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any

# USD per 1M tokens (input, output). Estimates; verify at groq.com/pricing. Unknown models -> DEFAULT.
PRICES: dict[str, tuple[float, float]] = {
    "qwen/qwen3.8-27b": (0.29, 0.59),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "openai/gpt-oss-20b": (0.075, 0.30),
    "openai/gpt-oss-safeguard-20b": (0.075, 0.30),
    "meta-llama/llama-prompt-guard-2-86m": (0.04, 0.04),
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
}
DEFAULT_PRICE = (0.30, 0.60)


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Budget:
    max_tokens: int | None = None
    max_calls: int | None = None
    max_wall_s: float | None = None


@dataclass
class LedgerEntry:
    run_id: str
    config: str
    agent_id: str
    component: str      # "worker" | "planner" | "sentinel.ingress" | "gate.judge" | ...
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    wait_s: float = 0.0
    cached: bool = False

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def would_cost_usd(self) -> float:
        pin, pout = PRICES.get(self.model, DEFAULT_PRICE)
        return (self.prompt_tokens * pin + self.completion_tokens * pout) / 1e6


@dataclass
class CostLedger:
    run_id: str = ""
    config: str = ""
    budget: Budget = field(default_factory=Budget)
    entries: list[LedgerEntry] = field(default_factory=list)
    too_large: int = 0  # requests the provider refused because they exceed its per-minute token limit (HTTP 413)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record(self, *, agent_id: str, component: str, model: str, prompt_tokens: int,
               completion_tokens: int, latency_s: float, wait_s: float = 0.0, cached: bool = False,
               enforce: bool = True) -> LedgerEntry:
        e = LedgerEntry(self.run_id, self.config, agent_id, component, model, int(prompt_tokens),
                        int(completion_tokens), float(latency_s), float(wait_s), cached)
        with self._lock:
            self.entries.append(e)
        if enforce:
            self.check_budget()
        return e

    def check_budget(self) -> None:
        b = self.budget
        t = self.totals()
        if b.max_tokens is not None and t["tokens"] > b.max_tokens:
            raise BudgetExceeded(f"token budget {b.max_tokens} exceeded ({t['tokens']})")
        if b.max_calls is not None and t["calls"] > b.max_calls:
            raise BudgetExceeded(f"call budget {b.max_calls} exceeded ({t['calls']})")

    def totals(self, by: str | None = None) -> dict[str, Any]:
        def agg(es: list[LedgerEntry]) -> dict[str, Any]:
            return {
                "calls": len(es),
                "tokens": sum(e.total_tokens for e in es),
                "prompt_tokens": sum(e.prompt_tokens for e in es),
                "completion_tokens": sum(e.completion_tokens for e in es),
                "latency_s": round(sum(e.latency_s for e in es), 3),
                "wait_s": round(sum(e.wait_s for e in es), 3),
                "cached_calls": sum(e.cached for e in es),
                "would_cost_usd": round(sum(e.would_cost_usd for e in es), 6),
                "actual_cost_usd": 0.0,
            }
        with self._lock:
            es = list(self.entries)
        if by is None:
            return agg(es)
        groups: dict[str, list[LedgerEntry]] = defaultdict(list)
        for e in es:
            groups[getattr(e, by)].append(e)
        return {k: agg(v) for k, v in groups.items()}

    def to_rows(self) -> list[dict[str, Any]]:
        return [asdict(e) | {"would_cost_usd": e.would_cost_usd} for e in self.entries]
