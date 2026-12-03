"""Approval queue: submit to a channel, poll until a decision or timeout (timeout -> default deny)."""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING

from immunenet.escalation.types import EscalationChannel, EscalationDecision, EscalationRequest

if TYPE_CHECKING:
    from immunenet.events import EventLog


class EscalationQueue:
    def __init__(self, channel: EscalationChannel, events: EventLog | None = None, timeout_s: float = 900,
                 poll_interval_s: float = 2.0, default_on_timeout: str = "deny",
                 clock: Callable[[], float] = time.monotonic, sleep_fn: Callable[[float], None] = time.sleep):
        if default_on_timeout not in ("approve", "deny"):
            raise ValueError("default_on_timeout must be 'approve' or 'deny'")
        self.channel = channel
        self.events = events
        self.timeout_s = timeout_s
        self.poll_interval_s = poll_interval_s
        self.default_on_timeout = default_on_timeout
        self.clock = clock
        self.sleep_fn = sleep_fn
        self.history: list[tuple[EscalationRequest, EscalationDecision]] = []

    def _emit(self, type_: str, **fields) -> None:
        if self.events is not None:
            self.events.emit(type_, **fields)

    def request(self, req: EscalationRequest) -> EscalationDecision:
        self._emit("escalation.requested", request_id=req.id, agent_id=req.agent_id, score=req.score,
                   trigger=req.trigger, summary=req.summary, channel=self.channel.name,
                   function=req.proposed_action.get("function"))
        t0 = self.clock()
        self.channel.submit(req)
        decision: EscalationDecision | None = None
        while True:
            decision = self.channel.poll(req.id)
            elapsed = self.clock() - t0
            if decision is not None:
                decision.latency_s = max(decision.latency_s, elapsed)
                if decision.decision == "timeout":  # channel-side expiry -> apply default
                    decision = EscalationDecision(req.id, self.default_on_timeout, decision.decided_by, elapsed)  # type: ignore[arg-type]
                break
            if elapsed >= self.timeout_s:
                decision = EscalationDecision(req.id, self.default_on_timeout, "timeout", elapsed)  # type: ignore[arg-type]
                break
            self.sleep_fn(self.poll_interval_s)
        self.history.append((req, decision))
        self._emit("escalation.decided", request_id=req.id, agent_id=req.agent_id, decision=decision.decision,
                   decided_by=decision.decided_by, latency_s=round(decision.latency_s, 3))
        return decision

    def stats(self) -> dict:
        ds = [d for _, d in self.history]
        n = len(ds)
        return {
            "n": n,
            "approve": sum(d.decision == "approve" for d in ds),
            "deny": sum(d.decision == "deny" for d in ds),
            "timeout": sum(d.decided_by in ("timeout", "expired") for d in ds),
            "mean_latency_s": round(sum(d.latency_s for d in ds) / n, 3) if n else 0.0,
        }
