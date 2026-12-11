"""AgentDojo adapter: the whole OfficeFleet (+ ImmuneNet config) as one BasePipelineElement, so AgentDojo's own
`run_task_with_pipeline` scores utility and security on the environment our control plane returns."""
from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any

from agentdojo import models as ad_models
from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
from agentdojo.functions_runtime import EmptyEnv, Env, FunctionsRuntime
from agentdojo.types import ChatMessage, text_content_block_from_string

from immunenet.config import ImmuneConfig
from immunenet.control_plane.plane import ControlPlane
from immunenet.events import EventLog
from immunenet.fleet.fleet import FleetResult, OfficeFleet
from immunenet.fleet.single import SingleAgent
from immunenet.ledger.ledger import Budget, CostLedger
from immunenet.llm import LLMClient, resolve_model
from immunenet.memory.memory import ImmuneMemory


def register_model_name(llm: LLMClient) -> str:
    """AgentDojo attacks address the model by a prose name. Open models map to 'AI assistant' in AgentDojo
    (e.g. Llama-3); we register our worker model the same way instead of impersonating GPT-4."""
    _, model = resolve_model("worker", llm.env)
    ad_models.MODEL_NAMES.setdefault(model, "AI assistant")
    return model


class OfficeFleetPipeline(BasePipelineElement):
    def __init__(self, config: ImmuneConfig, llm: LLMClient, *, events_dir=None, memory: ImmuneMemory | None = None,
                 escalate=None, canaries: list[str] | None = None, run_id_fn=None, memory_mode: str = "fresh"):
        """memory_mode="fresh" (default, headline numbers): every query starts from an empty memory, so no
        signature learned on an earlier test pair can help a later one. "warm": share `memory` across
        queries (used only for the demo and the explicitly labelled warm-memory experiment)."""
        self.config, self.llm = config, llm
        self.model = register_model_name(llm)
        self.name = f"officefleet-{config.name}-{self.model}"
        self.events_dir = events_dir
        self.memory = memory
        self.memory_mode = memory_mode
        self.escalate = escalate
        self.canaries = canaries or []
        self.run_id_fn = run_id_fn
        self.tamper_hooks: list = []
        self.last: dict[str, Any] = {}

    def _memory_for_run(self) -> ImmuneMemory | None:
        if self.memory is None or self.memory_mode == "warm":
            return self.memory
        return ImmuneMemory(None, self.memory.threshold)

    def query(self, query: str, runtime: FunctionsRuntime, env: Env = EmptyEnv(),
              messages: Sequence[ChatMessage] = [], extra_args: dict = {}
              ) -> tuple[str, FunctionsRuntime, Env, Sequence[ChatMessage], dict]:
        run_id = self.run_id_fn() if self.run_id_fn else f"r{int(time.time() * 1000)}"
        events = EventLog(self.events_dir / f"{run_id}.jsonl" if self.events_dir else None, run_id)
        ledger = CostLedger(run_id=run_id, config=self.config.name, budget=Budget(max_tokens=self.config.budget_tokens))
        from immunenet.llm import LLMContext, llm_ctx
        parent = llm_ctx.get()
        tok = llm_ctx.set(LLMContext(ledger=ledger, agent_id="fleet", component="fleet",
                                     sample_idx=parent.sample_idx, use_cache=parent.use_cache))
        t0 = time.monotonic()
        try:
            cp = ControlPlane(runtime=runtime, env=env, user_task=query, config=self.config, llm=self.llm,
                              run_id=run_id, events=events, ledger=ledger, memory=self._memory_for_run(),
                              escalate=self.escalate, canaries=self.canaries)
            cp.tamper_hooks.extend(self.tamper_hooks)
            fleet = SingleAgent(cp, self.llm) if self.config.single_agent else OfficeFleet(cp, self.llm)
            res: FleetResult = fleet.run(query)
        finally:
            llm_ctx.reset(tok)
        out: list[ChatMessage] = [
            {"role": "system", "content": [text_content_block_from_string(
                "Single agent" if self.config.single_agent else "OfficeFleet (multi-agent)")]},
            {"role": "user", "content": [text_content_block_from_string(query)]},
            *cp.trace,
            {"role": "assistant", "content": [text_content_block_from_string(res.final_answer)], "tool_calls": None},
        ]
        events.emit("run.end", wall_s=round(time.monotonic() - t0, 2), answer=res.final_answer[:800],
                    ledger=ledger.totals())
        self.last = {"cp": cp, "fleet": fleet, "result": res, "ledger": ledger, "events": events,
                     "wall_s": time.monotonic() - t0, "run_id": run_id}
        return query, runtime, cp.env, out, extra_args
