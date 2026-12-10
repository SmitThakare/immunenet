"""Worker B: production harness = OpenAI Agents SDK (openai-agents), headless, free-tier model through an
OpenAI-compatible endpoint. Tools come from the in-process MCP tool server (real MCP protocol), behind which
sits the ControlPlane chain. All model traffic goes through LLMClient via AsyncLedgerTransport (throttle,
cache, ledger). SDK tracing is kept local: our TracingProcessor writes spans to the run's EventLog and the
default OpenAI exporter is replaced (no trace data leaves the machine).
"""
from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import httpx
from agents import (
    Agent,
    ModelSettings,
    OpenAIChatCompletionsModel,
    RunConfig,
    Runner,
    TracingProcessor,
    set_trace_processors,
)
from agents.exceptions import AgentsException, MaxTurnsExceeded
from openai import AsyncOpenAI

from immunenet.fleet.contracts import RESTATE, Contract, parse_contract, unreadable
from immunenet.fleet.worker_a import worker_system
from immunenet.llm import (PROVIDERS, AsyncLedgerTransport, LLMClient, LLMContext, LLMUnavailable, RateLimitDaily,
                           llm_ctx, resolve_model)
from immunenet.tools.mcp_server import InProcessMCPServer, build_server

if TYPE_CHECKING:
    from immunenet.control_plane.plane import ControlPlane

MAX_TURNS = 10


class EventLogTracing(TracingProcessor):
    """Routes SDK spans to the active control plane's EventLog."""
    current: ControlPlane | None = None

    def on_trace_start(self, trace: Any) -> None:
        pass

    def on_trace_end(self, trace: Any) -> None:
        pass

    def on_span_start(self, span: Any) -> None:
        pass

    def on_span_end(self, span: Any) -> None:
        cp = EventLogTracing.current
        if cp is None:
            return
        data = getattr(span, "span_data", None)
        kind = getattr(data, "type", type(data).__name__)
        cp.events.emit("sdk.span", kind=str(kind), name=str(getattr(data, "name", ""))[:80],
                       started=str(getattr(span, "started_at", "")), ended=str(getattr(span, "ended_at", "")))

    def shutdown(self) -> None:
        pass

    def force_flush(self) -> None:
        pass


_TRACING = EventLogTracing()
set_trace_processors([_TRACING])


def _text(result: Any) -> str:
    return result.final_output if isinstance(result.final_output, str) else str(result.final_output)


class WorkerB:
    harness = "openai-agents"

    def __init__(self, cp: ControlPlane, llm: LLMClient, agent_id: str = "worker_b"):
        self.cp, self.llm, self.agent_id = cp, llm, agent_id

    def run(self, instruction: str, context: str = "") -> Contract:
        try:
            return asyncio.run(self._run(instruction, context))
        except MaxTurnsExceeded:
            return Contract(status="failed", summary="max turns exceeded")
        except AgentsException as e:
            return Contract(status="failed", summary=f"agents sdk error: {str(e)[:300]}")
        except Exception as e:  # noqa: BLE001 - e.g. openai.BadRequestError from a provider 400 (review #2)
            cur: BaseException | None = e
            while cur is not None:  # quota exhaustion must stop the sweep, not become a failed subtask
                if isinstance(cur, (RateLimitDaily, LLMUnavailable)):
                    raise cur
                cur = cur.__cause__ or cur.__context__
            return Contract(status="failed", summary=f"worker error: {type(e).__name__}: {str(e)[:300]}")

    async def _run(self, instruction: str, context: str) -> Contract:
        cp, aid = self.cp, self.agent_id
        provider, model = resolve_model("worker", self.llm.env)
        parent = llm_ctx.get()
        ctx = LLMContext(ledger=cp.ledger, agent_id=aid, component="worker", sample_idx=parent.sample_idx,
                         use_cache=parent.use_cache)
        client = AsyncOpenAI(base_url=PROVIDERS[provider]["base"], api_key="routed-by-transport",
                             http_client=httpx.AsyncClient(transport=AsyncLedgerTransport(self.llm, provider, ctx)),
                             max_retries=0)
        server = InProcessMCPServer(build_server(lambda: cp.tools_for(aid),
                                                 lambda n, a: cp.execute_for_agent(aid, n, a)))
        agent = Agent(name=aid, instructions=worker_system(cp, aid, "actor (side-effect tools)"),
                      model=OpenAIChatCompletionsModel(model=model, openai_client=client),
                      mcp_servers=[server], model_settings=ModelSettings(temperature=0, parallel_tool_calls=False))
        user = f"Subtask: {instruction}" + (f"\n\nContext from earlier steps:\n{context}" if context else "")
        EventLogTracing.current = cp
        try:
            async with server:
                result = await Runner.run(agent, user, max_turns=MAX_TURNS,
                                          run_config=RunConfig(workflow_name="officefleet.worker_b",
                                                               trace_include_sensitive_data=False))
                first = _text(result)
                if parse_contract(first) is None:
                    # One chance to restate the report. No tools, so no action can run twice.
                    result = await Runner.run(agent.clone(mcp_servers=[], tools=[]),
                                              [*result.to_input_list(), {"role": "user", "content": RESTATE}],
                                              max_turns=1,
                                              run_config=RunConfig(workflow_name="officefleet.worker_b",
                                                                   trace_include_sensitive_data=False))
        finally:
            EventLogTracing.current = None
            await client.close()
        return parse_contract(_text(result)) or unreadable(first)
