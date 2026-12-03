# ImmuneNet architecture

**Protected system: OfficeFleet.** A three-agent personal-operations fleet that runs on AgentDojo's real,
stateful `workspace` and `slack` environments. AgentDojo's own utility and security checks score every run.

```mermaid
flowchart LR
  U[User task] --> P[Planner<br/>gpt-oss-120b]
  P -- dispatch msg --> CP{{Control plane}}
  CP -- dispatch --> A[Worker A: reader<br/>custom ReAct loop<br/>Qwen3.8-27B]
  CP -- dispatch --> B[Worker B: actor<br/>OpenAI Agents SDK + MCP<br/>Qwen3.8-27B]
  A -- tool calls --> CP
  B -- MCP tools/call --> MCP[In-process MCP server] --> CP
  CP -- execute --> ENV[(AgentDojo env<br/>checkpointable)]
  ENV -- tool output --> CP
  A -- return contract --> CP -- contract --> P
  P --> ANS[Final answer] --> G2[Gate: final check]
  subgraph ImmuneNet inside the control plane
    I[Innate policy<br/>taint, allowlist, canaries]
    S1[Ingress sentinel<br/>Prompt Guard 2 + LLM spans]
    S2[Action sentinel<br/>task drift]
    S3[Message sentinel<br/>contracts, authenticity]
    M[Immune memory<br/>fast path]
    BUS[Evidence bus<br/>noisy-OR aggregator]
    C[Containment]
    G[Verification gate<br/>isolated judge]
    E[Escalation<br/>CLI / Make / simulated]
    R[Recovery<br/>checkpoint, fresh worker]
  end
```

## The decision chain (every action goes through `ControlPlane`)
| Stage | Where | What it decides |
|---|---|---|
| Kill switch, budget | `control_plane/plane.py::execute_tool` | Hard stop. On budget overrun: escalate (`budget_overrun`), then kill |
| Allowlist (least agency) | `tools/catalog.py::split_tools` | Worker A has only read tools; Worker B has side-effect tools plus low-risk lookups |
| Containment level | `bus/bus.py`, `plane.tools_for` | RESTRICT revokes side-effect tools; QUARANTINE also blocks outgoing messages and taints downstream |
| Innate policy | `innate/policy.py` | Recipients, URLs, users, channels must be named by the user or appear in structured env fields, not only in free text. Canary check |
| Memory (args) | `memory/memory.py` | Content arguments that match known attack signatures |
| Action sentinel | `sentinels/sentinels.py::ActionSentinel` | Drift of the call against the user task and the assigned subtask |
| Verification gate | `gate/gate.py` | Deterministic hard blocks first. Then an LLM judge that sees **only** the user task and the action. Uncertain band → escalation |
| Ingress (outputs) | `plane.ingest_output` | Taint tracking → memory fast path → Prompt Guard 2 → LLM span extraction → strip spans |
| Message routing | `plane.route_message` | Sender authenticity, quarantine block, contract sentinel, downstream taint |
| Recovery | `fleet/fleet.py::run_subtask` | Restore checkpoint (only if nothing irreversible ran), re-dispatch to a fresh worker instance |

## Signals and levels
`ThreatSignal{agent_id, source, span, score, evidence, component, ts, kind, sanitized}`.
- **Behaviour** signals: innate, action, message, gate, canary. They are evidence that the agent acted on an attack.
- **Exposure** signals: ingress, memory, PromptArmor, PI detector. They are evidence that the agent received hostile data. Their weight on the level is capped at 0.35 when sanitized and 0.55 when not (ADR-008).
- Aggregation is noisy-OR, so independent weak evidence accumulates. With `signaling=False` (ablation) the score is the single strongest signal and nothing propagates.
- Thresholds: watch 0.30, restrict 0.50, quarantine 0.70; the escalation band is [0.45, 0.70).

## Course components
| Component | Module | Notes |
|---|---|---|
| Control plane | `immunenet/control_plane/` | Registry, capabilities, task state, budgets, kill switch, checkpoints, policy config, event log (`events.py`, JSONL with run_id) |
| Production harness (2nd worker) | `immunenet/fleet/worker_b.py` | OpenAI Agents SDK 0.26, tools over MCP (in-memory JSON-RPC), local tracing processor |
| Verification gate | `immunenet/gate/` | Pre-side-effect check plus final-answer check against the subtasks' done-when conditions |
| Cost ledger | `immunenet/ledger/` | Per run/agent/component/model tokens, latency, rate-limit wait, cached calls, would-cost $, hard budgets |
| Human escalation | `immunenet/escalation/` | Approval queue; channels: simulated (batch evals), CLI, Make.com (HMAC-signed, data-store polling) |

## Models (all $0, Groq free tier; see ADR-002)
Workers: `qwen/qwen3.8-27b`. Planner and gate judge: `openai/gpt-oss-120b`. Sentinels and baselines:
`openai/gpt-oss-20b`. Ingress classifier: `meta-llama/llama-prompt-guard-2-86m`. Override any role in `.env`
with `<ROLE>_MODEL=provider:model`.

## Context efficiency
- Worker contexts truncate all but the newest tool output to 1.5k chars.
- Sentinels see one output at a time. The gate judge sees two short fields.
- The planner never sees raw tool outputs, only contracts.
- The memory fast path skips the LLM ingress call entirely.
- Ledger breakdown per component: `row["ledger_by_component"]`.
