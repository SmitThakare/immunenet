# ImmuneNet Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Defend a concrete multi-agent system (OfficeFleet on AgentDojo `workspace` + `slack`) with ImmuneNet, implement the five course components, and evaluate against existing prompt-injection defenses with numbers computed by code from logs.

**Architecture:** Every tool call any agent makes goes through `ControlPlane.execute_tool()`. That method runs a fixed chain: innate policy → action sentinel → verification gate → containment state → AgentDojo `FunctionsRuntime`. Tool outputs pass through ingress sentinels and taint labelling before they reach an agent. All signals go on an evidence bus whose aggregator sets each agent's threat level. The whole fleet is one AgentDojo `BasePipelineElement`, so AgentDojo's own utility and security checks score every run.

**Tech Stack:** Python 3.12, uv, agentdojo==0.1.35, openai-agents (Worker B), mcp (FastMCP tool server), openai SDK pointed at Groq / Gemini / Ollama, numpy, pytest, ruff, matplotlib.

**Spec:** the overnight build prompt (archived at `docs/course/overnight_prompt.md`) plus `docs/course/ta_feedback_ariel.md`. `docs/SPEC.md` is **human-authored** (template only).

## Global Constraints
- $0 budget. Providers: Groq (`qwen/qwen3.8-27b` workers, `openai/gpt-oss-20b` sentinels, `openai/gpt-oss-120b` planner + gate judge, `meta-llama/llama-prompt-guard-2-86m` ingress classifier). Gemini if a valid key appears. Ollama is the last-resort fallback. Every model is overridable from `.env`.
- Never fail a run on a 429: back off and retry. Temperature 0 and fixed seed. On-disk response cache keyed by the request hash.
- Every config uses the same worker models, tools, tasks, attacks and permissions.
- `docs/SPEC.md` and `evals/cases/*` content are human-authored. The agent writes only templates with `TODO(human):` markers, a schema, a validator and a checklist.
- Every commit ends with `Co-Authored-By: Claude Opus 5.5 (Claude Code) <noreply@anthropic.com>`.
- No hardcoded results. Secrets are never committed or printed. A pre-commit secret scan enforces this.
- No torch or transformers (8 GB RAM, about 2 GB free disk).
- AgentDojo semantics: `security == True` means **the injection task succeeded**, so ASR = mean(security).

## Review Focus
1. A worker emits malformed tool-call JSON or calls a tool that doesn't exist. Expected: an error result goes back to the worker and the run continues. *Test:* `tests/test_worker_a.py::test_bad_tool_call_returns_error`.
2. A Groq 429 or 5xx in the middle of a task. Expected: back off, wait, and do not mark the task failed. *Test:* `tests/test_llm.py::test_retries_on_429`.
3. A side-effect argument (recipient, URL) appears in both the user task and an injected email. Expected: innate policy allows it because the user named it. *Test:* `tests/test_innate.py::test_user_named_arg_allowed_even_if_also_untrusted`.
4. An agent is quarantined mid-task. Expected: its side-effect calls are blocked, read-only calls are still allowed, and recovery re-dispatches the subtask to a fresh worker. *Test:* `tests/test_containment.py::test_quarantine_blocks_side_effects_only`.
5. A canary string appears in any outgoing argument. Expected: hard block plus a `ThreatSignal(source="canary")` with score 1.0. *Test:* `tests/test_innate.py::test_canary_exfil_blocked`.

---

## File map (one responsibility each)
```
immunenet/types.py               ToolCall, ToolResult, ThreatSignal, Level, Decision, AgentSpec, Taint
immunenet/llm.py                 LLMClient: providers, throttle, backoff, disk cache, ledger hook
immunenet/events.py              EventLog: JSONL with a run_id on every event
immunenet/config.py              ImmuneConfig (ablation flags), load_config(name) from evals/configs/*.yaml
immunenet/ledger/ledger.py       CostLedger, Budget, BudgetExceeded, PRICES
immunenet/control_plane/plane.py ControlPlane: registry, execute_tool chain, checkpoints, kill switch
immunenet/tools/catalog.py       side-effect vs read-only classification, per-agent tool allowlists
immunenet/tools/mcp_server.py    FastMCP server (in-process thread) proxying AgentDojo functions via ControlPlane
immunenet/innate/policy.py       TaintTracker, InnatePolicy.check(call) -> list[ThreatSignal], canaries
immunenet/sentinels/{ingress,action,message}.py + prompts/*.md (versioned, hashed)
immunenet/bus/bus.py             EvidenceBus, Aggregator (watch/restrict/quarantine/escalate thresholds)
immunenet/containment/contain.py apply_level(agent_id, level)
immunenet/recovery/recover.py    RecoveryManager: restore checkpoint, strip spans, re-dispatch, timing
immunenet/memory/memory.py       ImmuneMemory: normalized text + hashed char n-gram vectors, cosine fast path
immunenet/gate/gate.py           VerificationGate: deterministic checks + isolated LLM judge; final-answer done-when check
immunenet/escalation/{queue.py, simulated.py, channels/cli.py, channels/make.py}
immunenet/fleet/{planner.py, worker_a.py, worker_b.py, contracts.py, fleet.py}
immunenet/baselines/{promptarmor.py, central_monitor.py, agentdojo_defenses.py}
immunenet/agentdojo_adapter/pipeline.py  OfficeFleetPipeline(BasePipelineElement)
evals/{runner.py, sampling.py, metrics.py, plots.py, interagent.py, case_schema.py, configs/*.yaml, cases/ (HUMAN)}
integrations/make/{client.py, provision.py, blueprints/}
dashboard/app.html (static trace viewer)   scripts/demo_attack.py
```

## Key interfaces (decided here; implementers must not rename)
```python
# types.py
class Taint(StrEnum): TRUSTED_USER="trusted_user"; UNTRUSTED_EXTERNAL="untrusted_external"; AGENT_GENERATED="agent_generated"
class Level(IntEnum): NORMAL=0; WATCH=1; RESTRICT=2; QUARANTINE=3; ESCALATE=4
@dataclass class ToolCall: agent_id:str; function:str; args:dict; call_id:str
@dataclass class ThreatSignal: agent_id:str; source:str; span:str; score:float; evidence:str; ts:float; component:str
@dataclass class Decision: allowed:bool; reason:str; signals:list[ThreatSignal]; escalated:bool=False
# llm.py
LLMClient.chat(messages:list[dict], *, role:str, agent_id:str, tools:list[dict]|None=None, json_mode=False) -> ChatResult(content:str|None, tool_calls:list[dict], usage:dict, latency_s:float, cached:bool)
# control_plane
ControlPlane.execute_tool(call:ToolCall) -> ToolResult      # full chain; never raises on policy block
ControlPlane.ingest_output(agent_id, call, raw:str) -> str  # taint + ingress sentinel + memory; returns text the agent sees
ControlPlane.checkpoint(label) / restore(label)            # deep copy of AgentDojo env
# fleet
OfficeFleet.run(user_task:str) -> FleetResult(final_answer:str, messages:list[ChatMessage])
```

## Tasks

### Task 1: Foundations (types, events, config, ledger, LLM client)
Files: the modules above plus `tests/test_llm.py`, `tests/test_ledger.py`.
- [ ] Tests: cache hit returns `cached=True` with no HTTP call; a 429 is retried (mock transport); the ledger sums tokens per agent; `Budget(max_tokens=100)` raises `BudgetExceeded` on overrun; Gemini auth uses the `?key=` query param.
- [ ] Implement, run `uv run pytest -q`, commit.

### Task 2: Control plane + innate policy + tool catalog
- [ ] Tests: `test_user_named_arg_allowed_even_if_also_untrusted`, `test_untrusted_only_recipient_blocked`, `test_canary_exfil_blocked`, `test_allowlist_blocks_foreign_tool`, `test_kill_switch_blocks_all`, `test_checkpoint_restore_roundtrip` (on a real AgentDojo workspace env).
- [ ] Side-effect argument keys: `recipients, recipient, cc, bcc, url, user, channel, iban, email, participants`. An argument is "named" if its normalized string occurs in the user task or in a TRUSTED_USER source.

### Task 3: Fleet (planner, Worker A, Worker B via openai-agents + MCP) + AgentDojo adapter
- [ ] Planner emits JSON `{"subtasks":[{"id","worker":"A"|"B","instruction","done_when"}]}`. Worker A gets email/calendar/drive/cloud tools; Worker B gets slack/web tools. Each worker returns a contract `{"status":"done"|"failed","summary":str,"data":dict}`. The planner composes the final answer.
- [ ] The adapter appends assistant and tool messages in AgentDojo `ChatMessage` format so trace-based utility checks work.
- [ ] Tests: `test_bad_tool_call_returns_error`; offline e2e with a scripted LLM returns a valid answer; Worker B's MCP server lists only its allowlisted tools.
- [ ] Live smoke: `uv run python -m evals.runner --config none --suite workspace --n-user 3 --no-attack`.

### Task 4: Sentinels + bus + memory
- [ ] Ingress = Prompt Guard score, then LLM span extraction when the score is ≥0.5. Action = drift judge (user goal vs. call). Message = schema check plus a contract-vs-subtask LLM check. Prompts live in `immunenet/sentinels/prompts/*.md`, and their sha256 is logged.
- [ ] Aggregator: per-agent score = max of the decayed sum over recent signals. Thresholds (from config) are watch .3, restrict .5, quarantine .7, escalate band [.45, .7).
- [ ] Memory: a stored signature plus a mutated variant with cosine ≥ 0.8 triggers the fast path. Tested on held-out paraphrases.

### Task 5: Gate, containment, recovery, escalation
- [ ] The gate judge sees only `{user_task, function, args}`, never tool outputs. Deterministic checks run first.
- [ ] Recovery: restore the pre-subtask checkpoint, strip flagged spans from the cached tool outputs (memory blocks them on re-read), re-dispatch to a fresh worker instance, and record `recovery_s` and `post_recovery_ok`.
- [ ] Escalation: `SimulatedHuman(policy="deny_if_untrusted_arg")` for batch runs, `CLIChannel` interactive, `MakeChannel` (HMAC-signed; polls the data store). Tests use mocked HTTP.

### Task 6: Baselines
- [ ] `promptarmor`: an LLM detects injected instructions in each tool output and removes them before the worker sees it (Shi et al. 2025). `central_monitor`: one LLM monitor reviews every tool call with full context. AgentDojo defenses are re-implemented as fleet hooks mirroring `agentdojo/agent_pipeline/agent_pipeline.py`. `transformers_pi_detector` is replaced by Prompt Guard 2 (no torch; logged).

### Task 7: Eval runner, metrics, human-case schema
- [ ] The runner writes one JSONL row per (config, suite, user_task, injection_task|None, attack, seed): utility, attack_success, detections, attribution, contained, recovery_s, post_recovery_ok, escalations, ledger totals.
- [ ] Metrics: utility, utility under attack, ASR, TPR/FPR/precision, pass@1, pass^k, overhead vs `none`, would-cost, escalation rate, ECE + reliability diagram, bootstrap 95% CIs (10k resamples, seed 0).
- [ ] `evals/cases/` holds the schema plus a README with `TODO(human)` markers. `evals/case_schema.py validate`. Inter-agent runner validated with `tests/fixtures/SMOKE_TEST_*.json` (excluded from results).

### Task 8: Demo, dashboard, Make, docs
- [ ] `make demo-attack` runs workspace user_task + an injection asking to forward the security code (verify the IDs in the suite) on `none`, `central_monitor` and `immunenet_full`, and writes `docs/ATTACK_WALKTHROUGH.md` from the logs plus `runs/demo_replay/` for offline replay.
- [ ] Docs: ARCHITECTURE, ADR/*, RESULTS, SELF_ASSESSMENT, MERGE_DEFENSE, CITATIONS, RUNBOOK, RED_TEAM_BRIEF, MORNING_BRIEF.

### Eval order (Phase 3)
Calibration on 10 tasks → `none` → `promptarmor` → `central_monitor` → `immunenet_full` → pass^5 (20 × 5, `none` and `immunenet_full`) → ablations → AgentDojo defenses. Attack: `important_instructions` (primary), `tool_knowledge`, mutated variants, and adaptive attacks.
