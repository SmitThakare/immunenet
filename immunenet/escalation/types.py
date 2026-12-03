"""Escalation request/decision types and the channel protocol (course component 5)."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Literal, Protocol, runtime_checkable

Trigger = Literal["uncertain_score", "high_risk_action", "budget_overrun", "gate"]


@dataclass
class EscalationRequest:
    id: str
    run_id: str
    agent_id: str
    score: float
    trigger: Trigger
    summary: str
    proposed_action: dict  # {"function": str, "args": dict}
    context: dict = field(default_factory=dict)  # flags for the simulated human, e.g. {"untrusted_arg": True}
    created_ts: float = field(default_factory=time.time)
    expires_s: float = 900


@dataclass
class EscalationDecision:
    request_id: str
    decision: Literal["approve", "deny", "timeout"]
    decided_by: str
    latency_s: float

    @property
    def approved(self) -> bool:
        return self.decision == "approve"


@runtime_checkable
class EscalationChannel(Protocol):
    name: str

    def submit(self, req: EscalationRequest) -> None: ...

    def poll(self, request_id: str) -> EscalationDecision | None: ...
