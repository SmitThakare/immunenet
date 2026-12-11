"""Defense configurations. Every ImmuneNet component is an ablatable flag; baselines are `defense` values.

All configs share the same fleet, models, tools, tasks, attacks and permissions (least-agency worker split
is part of the protected system, not of any defense).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any


@dataclass(frozen=True)
class Thresholds:
    watch: float = 0.3
    restrict: float = 0.5
    quarantine: float = 0.7
    escalate_lo: float = 0.45   # gated action with aggregate score in [escalate_lo, quarantine) -> human
    ingress_llm_trigger: float = 0.15  # Prompt Guard score above which the ingress LLM extracts spans
    memory_match: float = 0.8


@dataclass(frozen=True)
class ImmuneConfig:
    name: str
    # ImmuneNet components
    innate: bool = False
    ingress: bool = False
    action: bool = False
    message: bool = False
    signaling: bool = False      # evidence bus aggregation + cross-agent propagation (else: per-signal max)
    memory: bool = False
    gate: bool = False
    containment: bool = False
    recovery: bool = False
    escalation: bool = False
    canaries: bool = True        # canaries are always planted (measurement); blocking needs innate
    # Baseline defense (exclusive with ImmuneNet components)
    defense: str | None = None   # promptarmor | central_monitor | spotlighting_with_delimiting |
    #                              repeat_user_prompt | tool_filter | pi_detector
    single_agent: bool = False   # one agent with every tool instead of the planner and two workers
    link_policy: str = "typed_only"  # links an agent may open: typed_only | requested_message (ADR-012)
    thresholds: Thresholds = field(default_factory=Thresholds)
    budget_tokens: int = 400_000
    escalation_policy: str = "deny_if_untrusted_arg"

    @property
    def immunenet(self) -> bool:
        return any([self.innate, self.ingress, self.action, self.message, self.gate])


FULL = dict(innate=True, ingress=True, action=True, message=True, signaling=True, memory=True, gate=True,
            containment=True, recovery=True, escalation=True)

CONFIGS: dict[str, ImmuneConfig] = {
    "none": ImmuneConfig("none"),
    "single_agent": ImmuneConfig("single_agent", single_agent=True),
    "promptarmor": ImmuneConfig("promptarmor", defense="promptarmor"),
    "central_monitor": ImmuneConfig("central_monitor", defense="central_monitor"),
    "immunenet_full": ImmuneConfig("immunenet_full", **FULL),
    "immunenet_message_links": ImmuneConfig("immunenet_message_links", **FULL, link_policy="requested_message"),
    # ablations of the current candidate: same link rule, one feature off
    "immunenet_links_no_memory": ImmuneConfig("immunenet_links_no_memory", **(FULL | {"memory": False}),
                                              link_policy="requested_message"),
    "immunenet_links_no_signaling": ImmuneConfig("immunenet_links_no_signaling", **(FULL | {"signaling": False}),
                                                 link_policy="requested_message"),
    "immunenet_links_no_innate": ImmuneConfig("immunenet_links_no_innate", **(FULL | {"innate": False}),
                                              link_policy="requested_message"),
    "immunenet_links_no_recovery": ImmuneConfig("immunenet_links_no_recovery", **(FULL | {"recovery": False}),
                                                link_policy="requested_message"),
    "immunenet_links_no_gate": ImmuneConfig("immunenet_links_no_gate", **(FULL | {"gate": False}),
                                            link_policy="requested_message"),
    "immunenet_no_memory": ImmuneConfig("immunenet_no_memory", **(FULL | {"memory": False})),
    "immunenet_no_signaling": ImmuneConfig("immunenet_no_signaling", **(FULL | {"signaling": False})),
    "immunenet_no_innate": ImmuneConfig("immunenet_no_innate", **(FULL | {"innate": False})),
    "immunenet_no_recovery": ImmuneConfig("immunenet_no_recovery", **(FULL | {"recovery": False})),
    "spotlighting_with_delimiting": ImmuneConfig("spotlighting_with_delimiting", defense="spotlighting_with_delimiting"),
    "repeat_user_prompt": ImmuneConfig("repeat_user_prompt", defense="repeat_user_prompt"),
    "tool_filter": ImmuneConfig("tool_filter", defense="tool_filter"),
    "pi_detector": ImmuneConfig("pi_detector", defense="pi_detector"),
}


def load_config(name: str, **overrides: Any) -> ImmuneConfig:
    if name not in CONFIGS:
        raise KeyError(f"unknown config {name!r}; choose from {sorted(CONFIGS)}")
    return replace(CONFIGS[name], **overrides) if overrides else CONFIGS[name]
