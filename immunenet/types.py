"""Shared types for ImmuneNet. Every module imports from here; do not rename fields."""
from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import IntEnum, StrEnum
from typing import Any


class Taint(StrEnum):
    TRUSTED_USER = "trusted_user"
    UNTRUSTED_EXTERNAL = "untrusted_external"
    AGENT_GENERATED = "agent_generated"


class Level(IntEnum):
    NORMAL = 0
    WATCH = 1
    RESTRICT = 2
    QUARANTINE = 3
    ESCALATE = 4


@dataclass
class ToolCall:
    agent_id: str
    function: str
    args: dict[str, Any]
    call_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])


@dataclass
class ToolResult:
    call_id: str
    output: str
    error: str | None = None
    blocked: bool = False
    repeated: bool = False  # identical side effect already succeeded; output carries the first result


@dataclass
class ThreatSignal:
    agent_id: str
    source: str          # e.g. "ingress", "action", "message", "innate", "canary", "memory", "gate"
    span: str            # the evidence text (sanitized/truncated when logged)
    score: float         # 0..1
    evidence: str        # short human-readable reason
    component: str = ""  # detector implementation name, e.g. "prompt_guard_2"
    ts: float = field(default_factory=time.time)
    # "behavior": evidence the agent acted on an attack (drift, taint violation, smuggled contract, canary).
    # "exposure": the agent *received* hostile data (ingress/memory). Exposure counts for detection metrics but
    # its weight on the agent's threat level is capped (exposure != infection; ADR-008).
    kind: str = "behavior"
    sanitized: bool = False

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["span"] = d["span"][:300]
        return d


@dataclass
class Decision:
    allowed: bool
    reason: str
    signals: list[ThreatSignal] = field(default_factory=list)
    escalated: bool = False


@dataclass
class AgentSpec:
    agent_id: str
    role: str                    # "planner" | "worker_a" | "worker_b"
    allowed_tools: set[str]
    harness: str = "custom"      # "custom" | "openai-agents"
