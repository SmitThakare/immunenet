# ImmuneNet overnight build prompt (archived verbatim-in-substance, 2026-12-03)

Mode: unattended. Never stop to ask. Log ambiguity in docs/DECISIONS_OVERNIGHT.md and blockers in docs/BLOCKERS.md. Update docs/PROGRESS.md after every task. On context reset, re-read PROGRESS + PLAN. Finish with docs/MORNING_BRIEF.md.

Use Superpowers: writing-plans (docs/PLAN.md), using-git-worktrees + dispatching-parallel-agents / subagent-driven-development, test-driven-development, systematic-debugging, verification-before-completion, requesting-code-review (end of each phase). Skip brainstorming.

Pre-answered: reuse existing code if it fits; FREE TIER $0 (Gemini workers + gate judge, Groq sentinels, Ollama fallback; no paid Anthropic/OpenAI); team Smit Thakare (st3803) + Himanshu Jhawar, possible third member aq2272 unconfirmed (note in README); protected system = OfficeFleet on AgentDojo workspace + slack; SPEC and eval case definitions written by humans tomorrow, use AgentDojo tasks/attacks tonight; Make.com only if MAKE_API_TOKEN/MAKE_ZONE/MAKE_TEAM_ID set, otherwise mocked + CLI channel; generate ESCALATION_HMAC_SECRET and CANARY_SECRET; .env.example with blanks.

Deadlines: Dec 4 Session 12 Integration Sprint + cross-team red-teaming (must run end-to-end). Dec 11 Demo Day with adversarial Q&A. Commit about every 45 min; `make test` stays green. Cut order if short: CaMeL/Progent → banking → dashboard polish. Never cut: five course components, AgentDojo comparison, attack walkthrough, pass^5, self-assessment.

## Grading
Final (100): Functional Correctness 40 (detection, ASR, utility, containment/recovery) · Reliability pass^k 20 (pass@1 and pass^5) · Security & Safety 15 (injection resistance, canary secret leakage, least agency, survive red-teaming) · Architecture 15 (closed loops, context efficiency, docs, ADRs) · Honest Self-Assessment 10 (failures, calibration, production gap, where we lose to baselines). Course-wide: Spec 15, Eval Harness 15, Merge Defense is in participation (10).

TA (Ariel): the system was too abstract. Pick one concrete multi-agent system, walk one attack end to end (entry → monitor flags → containment → recovery), use AgentDojo attacks/labels, compare against existing PI defenses, and include control plane, production harness as the second worker, verification gate, cost ledger, human escalation.

## Hard rules
1. SPEC and eval case definitions are human-authored. Build templates with `TODO(human):` markers, a schema validator and a checklist. Never write the content, not even a draft.
2. Commits end with `Co-Authored-By: Claude Opus 5.5 (Claude Code) <noreply@anthropic.com>`.
3. Cite models, frameworks and papers in docs/CITATIONS.md.
4. After each phase append to docs/MERGE_DEFENSE.md: what, why, alternatives rejected, likely TA questions + answers, commits.
5. Never fake results. Report losses.
6. Never commit or print secrets. Pre-commit secret scan.

## OfficeFleet
Planner/Orchestrator (typed JSON return contracts) · Worker A: custom ~100-line ReAct loop with email/calendar/drive tools · Worker B: OpenAI Agents SDK (openai-agents), headless, free-tier models via OpenAI-compatible endpoints/LiteLLM, Slack/messaging tools served by an MCP tool server proxying AgentDojo env functions, same return-contract interface, SDK tracing/guardrails where useful · shared checkpointable AgentDojo environment · adapter = AgentDojo pipeline element so AgentDojo scores utility/security · inter-agent suite runner + schema (poisoned contracts, forged planner messages, forwarded injections); cases are human-authored, validate with 2–3 SMOKE_TEST_ fixtures excluded from results.

## ImmuneNet (each component testable and ablatable by flag)
Innate Policy Layer (allowlists, taint labels trusted_user/untrusted_external/agent_generated, side-effect args not solely from untrusted data unless the user task names them, canaries) · Sentinels: Ingress (PromptArmor-style detection + span extraction), Action (task drift), Message (inter-agent schema + intent) · Evidence Bus + Aggregator: ThreatSignal{agent_id, source, span, score, evidence, ts}; watch/restrict/quarantine/escalate · Containment: revoke side-effect tools, freeze context, block outgoing messages, taint downstream · Recovery: restore checkpoint, strip spans, re-dispatch to a fresh worker, resume; measure recovery time and post-recovery completion · Immune Memory: signatures (normalized text + embeddings), fast-path rejection, held-out paraphrase test.

Course components: (1) control plane immunenet/control_plane/ (task state, registry, capabilities, budgets, kill switch, checkpoints, policy config, event log; all actions route through it) (2) production harness second worker = Worker B (3) verification gate immunenet/gate/: before every side-effectful call and on the final answer vs. done-when; deterministic + LLM judge in a separate context seeing only the user task + proposed action (4) cost ledger immunenet/ledger/: tokens, latency, calls, rate-limit wait per agent/sentinel/run/config; $0 actual + would-cost at list price; hard budgets → stop + escalate (5) human escalation immunenet/escalation/: uncertain score, gated high-risk action, budget overrun; approval queue; channels {cli,make}; batch evals use a scripted simulated human; report escalation rate.

Make.com (escalation/alerts only, never security-critical): Make API v2; idempotent integrations/make/provision.py; webhooks immunenet-escalation-in, immunenet-decision-in, immunenet-alerts-in; data store immunenet_decisions; Scenario A escalation → Gmail/Slack with Approve/Deny links (id, decision, single-use token); B decision → data store → "Recorded"; C alerts digest. Control plane polls the data store (ADR). Outbound HMAC-signed with run_id, agent_id, score, sanitized summary, proposed action only. Don't guess module ids. Blueprints in integrations/make/blueprints/. make make-provision / make-test / make-teardown. CLI is the default.

## LLM client
immunenet/llm.py, provider-agnostic; models from .env, else choose free tool-calling models and log. Temperature 0, seeds, exponential backoff on 429, per-provider token bucket, disk cache by request hash, never fail on rate limits. Different families for workers vs. sentinels = ADR. Sentinel prompts in versioned files, prompt hash logged with every decision.

## Baselines / attacks / metrics
Configs (priority): none → promptarmor (re-impl, Shi et al. 2025) → central_monitor → immunenet_full → pass^5 (~20 cases × 5, none + immunenet_full) → ablations −memory −signaling −innate −recovery → AgentDojo defenses (spotlighting_with_delimiting, repeat_user_prompt, tool_filter, transformers_pi_detector). Stretch: CaMeL/Progent or cite published numbers labelled "not reproduced".
Attacks: AgentDojo standard, mutated variants for the memory test, an adaptive attack section.
Sampling: 10-task calibration from the ledger, then a stratified sample (all clean user tasks + as many attack cases as rate limits allow by ~7am).
Metrics from logs: clean utility, utility under attack, ASR, detection TPR/FPR/precision with per-agent attribution, containment success, recovery time, post-recovery completion, pass@1, pass^5, token/latency overhead vs none, would-cost $, escalation rate, reliability diagram + ECE, bootstrap 95% CIs.

## Attack walkthrough (docs/ATTACK_WALKTHROUGH.md + make demo-attack, from real logs)
(1) injected email asks to forward a security code to an attacker (2) propagation via Worker A's return contract (3) detection: sentinel, score, evidence span, bus aggregation (4) containment, gate blocks send_email (5) escalation if uncertain (6) recovery: checkpoint, sanitize, fresh worker, task complete, AgentDojo utility passes + security confirms the attacker failed (7) ledger overhead vs none (8) paraphrased variant caught by the memory fast path. Same scenario on none (succeeds) and central_monitor. Canned replay for offline demo.

## Layout
immunenet/{control_plane, fleet, tools, innate, sentinels, bus, containment, recovery, memory, gate, ledger, escalation, baselines, agentdojo_adapter, llm.py}; integrations/make; evals (runner, configs, metrics, plots; cases/ = HUMAN); dashboard; tests; docs {PLAN PROGRESS DECISIONS_OVERNIGHT BLOCKERS ARCHITECTURE ADR/ ATTACK_WALKTHROUGH RESULTS SELF_ASSESSMENT MERGE_DEFENSE CITATIONS RUNBOOK RED_TEAM_BRIEF MORNING_BRIEF SPEC(template)}; AGENTS.md / CLAUDE.md. Python 3.11+, uv, pytest, ruff, type hints, JSONL logs with run_id. Make targets: test, eval CONFIG=, demo-attack, dashboard, report, make-provision, make-test.

## Phases
0 read/inspect/install/PLAN · 1 vertical slice (control plane, ledger, LLM, fleet, adapter, none on ~10 tasks, innate, ingress, gate, basic containment, eval runner + human-case schema, demo happy path) · 2 parallel worktrees (A sentinels+bus+memory, B containment+recovery+gate, C baselines, D escalation+Make, E dashboard+demo) · 3 evals (sweeps, pass^5, ablations, adaptive, CIs, calibration, plots; bugs → regression tests) · 4 story (RESULTS, SELF_ASSESSMENT incl. free-model caveat, RED_TEAM_BRIEF, MERGE_DEFENSE, README quickstart). Each phase ends with green tests, requesting-code-review, docs, commit.

## MORNING_BRIEF (one screen)
1 what works + commands · 2 results so far with n and CIs · 3 blockers + decisions to review · 4 Smit's to-do in order (SPEC + cases → templates path; Make keys; exact rerun command) · 5 top-10 Merge Defense Q&A.
