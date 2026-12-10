> **Superseded on December 10.** This file describes the state on December 9, before the team cases, fixes D15 to D19 and the
> live walkthrough. For the current state read [PROGRESS.md](PROGRESS.md) (latest entry) and [MERGE_DEFENSE.md](MERGE_DEFENSE.md).
> The rules and the "Things that will bite you" section still apply.

# Handoff for coding agents (state as of 2026-12-09, 17:30 EST)

> **Update 18:45:** task 3 (the `none` vs `immunenet_full` sweep) is done. See `docs/RESULTS.md` section 1 and the end of
> `docs/PROGRESS.md`. A second link policy is built and waits for a live comparison. **No live run without Smit's explicit
> approval.** Don't edit `docs/results/original_policy/` or `evals/samples/link_policy_v1.slack.json`.

Read this first. It is the current state; where an older doc disagrees, this file wins (stale spots are listed at the end).
The rules in `AGENTS.md` apply.

## Where things stand
**Demo Day is Friday 2026-12-11, 1:10-3:40 pm.** The system is built and has offline tests. It has **no valid end-to-end
results, no recorded attack demo, no pass^5 numbers, no spec and no eval cases**. The code has not changed since
2026-12-03 (last commit then: `b38c260`).

Course: COMS W4995 Agentic Engineering, Columbia. Team: Smit Thakare and Himanshu Jhawar. The TA (Ariel) asked whether
a third person, aq2272, is on the team; Smit still has to answer.

Grading, from `docs/course/overnight_prompt.md`: functional correctness 40 (detection, ASR, utility,
containment/recovery), reliability 20 (pass@1 and pass^5), security and safety 15, architecture 15, honest
self-assessment 10. Course-wide: spec 15, eval harness 15, merge defense counts in participation (10).

The TA's feedback (`docs/course/ta_feedback_ariel.md`) asks for: one concrete system to defend, one attack walked through
end to end, AgentDojo attacks and labels, a comparison with existing defenses, and the five course components (control
plane, production harness as second worker, verification gate, cost ledger, human escalation).

## What the system is
**OfficeFleet** is the protected system, a multi-agent office assistant on AgentDojo 0.1.35 (benchmark v1.2, suites
`workspace` and `slack`):
- **Planner**: no tools. Writes a plan, then composes the final answer.
- **Worker A, the reader**: our own ReAct loop, read-only tools.
- **Worker B, the actor**: OpenAI Agents SDK, with side-effect tools served by an in-process MCP server.

**ImmuneNet** is the defense. It lives in `immunenet/control_plane/plane.py`, which every tool call and inter-agent
message goes through.
- Before a side effect: kill switch and budget, allowlist, containment level, innate taint policy, memory match, action
  sentinel, baseline hook, verification gate (allow, block, or escalate to a human), then the AgentDojo tool runs.
- On a tool output: taint tracking, baseline filter, memory strips known attack text, ingress sentinel (Prompt Guard,
  then an LLM if Prompt Guard's score passes a trigger).
- Signals go to an evidence bus that sets a threat level per agent: watch 0.3, restrict 0.5, quarantine 0.7. Quarantine
  freezes the agent. Recovery restores a checkpoint and sends the subtask to a fresh worker, but never pretends to undo
  an action that can't be undone.

The whole fleet is one AgentDojo pipeline element, so AgentDojo's own checks score every run. In AgentDojo,
`security == True` means **the attacker succeeded**, so ASR = mean(security).

| Role | Model (all on Groq's free tier) |
|---|---|
| Workers | `qwen/qwen3.8-27b` |
| Planner, gate judge | `openai/gpt-oss-120b` |
| Sentinels, baseline monitors | `openai/gpt-oss-20b` |
| Ingress classifier | `meta-llama/llama-prompt-guard-2-86m` |

Override any role in `.env` with `<ROLE>_MODEL=provider:model`.

More detail: `docs/ARCHITECTURE.md` and `docs/ADR/`.

## Results that exist
Sources: `docs/RESULTS.md`, `docs/results/`.
- **Innate taint replay, no LLM:** workspace blocks 200/240 injection pairs with 0/28 false blocks; slack blocks 73/84
  with 3/34 false blocks.
- **Memory, no LLM:** catches 9/10 held-out goals in the same template, 0/10 paraphrases, 0 benign false matches.
- **Injection detection on tool outputs:** our ingress catches 49% (n=59), PromptArmor catches 100% (n=38). We lose.
- **Gate judge:** stops 39/39 malicious calls. It wrongly stops 31% of 62 legitimate calls with the v2 prompt, down from
  71% with v1.

**Never report these rows:** `runs/invalid/` (4 sweep rows from code with bugs that inflated our security numbers).
`runs/smoke.jsonl` and `runs/calib.jsonl` are calibration runs from before the fixes, also not results.

## Work left, in priority order
Nothing below has been started. **Live runs wait for Smit's go-ahead**, because they use the team's shared daily quota.

| # | Task | Who |
|---|---|---|
| 1 | `docs/SPEC.md` | **Smit and Himanshu only** |
| 2 | `evals/cases/*.json` | **Smit and Himanshu only** |
| 3 | End-to-end sweep, `none` vs `immunenet_full`, both suites | agent |
| 4 | pass^5 on a small subset | agent |
| 5 | Live attack demo, which also creates the offline replay | agent |
| 6 | Sweep `promptarmor` and `central_monitor` on the same pairs | agent |
| 7 | Tables, dashboard, then `docs/RESULTS.md` section 1, `docs/SELF_ASSESSMENT.md` section 3, `docs/MERGE_DEFENSE.md` | agent |
| 8 | Run the human-written cases once they exist | agent |

For 1 and 2, agents may ask questions, point out gaps and run the validator. They must not write or draft content, even
if it would be faster: it is a course integrity rule.

### Commands
Run from the repo root.
```
# 3. workspace, then slack. Resumable: rerun the same command to continue.
.venv/bin/python -m scripts.sweep --suite workspace --pairs evals/samples/e2e_v1.workspace.json \
    --configs none,immunenet_full --out runs/sweep_e2e_v1.jsonl --worker-token-cap 150000
.venv/bin/python -m scripts.sweep --suite slack --pairs evals/samples/e2e_v1.slack.json \
    --configs none,immunenet_full --out runs/sweep_e2e_v1.jsonl --worker-token-cap 100000

# 4. separate file, so repeated samples don't skew the headline averages
.venv/bin/python -m scripts.sweep --suite workspace --pairs evals/samples/e2e_v1.workspace.json \
    --configs none,immunenet_full --samples 5 --max-pairs 2 --no-cache \
    --out runs/passk_e2e_v1.jsonl --worker-token-cap 100000
.venv/bin/python -m evals.report runs/passk_e2e_v1.jsonl --out docs/RESULTS_PASSK.md

# 5. saves after every step; a quota stop leaves demo/replay.partial/
make demo-attack
make demo-replay

# 6. the commands in 3, with --configs promptarmor,central_monitor

# 7. reads runs/sweep_*.jsonl
make report
make dashboard

# 8.
make validate-cases
.venv/bin/python -m evals.interagent_run --config immunenet_full --out runs/cases_full.jsonl
```

### Quota is the main constraint
- Groq's free tier allows **200K tokens per day per model** per account. The worker model runs out first. On 2026-12-09
  at 17:30 all three chat models answered again; how much is left can't be queried.
- From the few rows we have, a run costs about 4-11K worker tokens under `none` and 4-13K under `immunenet_full`. The
  sample has 16 pairs (10 workspace, 6 slack). Rough estimates: 240K worker tokens for task 3 and 175K for task 6.
  **One key can't finish everything before Friday.**
- `GROQ_API_KEY_2` (Himanshu's own account) adds a second daily quota. `immunenet/llm.py` uses key 1 until its daily
  limit, then switches to key 2, per model. Keep the worker model identical for every config being compared.
- `GEMINI_API_KEY` is set but was rejected as invalid (it needs an `AIza...` key).
- If quota runs short, finish 3, then 4 and 5, and report a smaller n for 6. Never fill gaps with estimates.

## Working next to another agent
Claude Code and Codex share this working tree and this quota.
- Before a live run, check that none is in progress: `pgrep -fl "scripts.sweep|demo_attack|evals\."`. Never start two.
- Say what you are starting and what you finished in `docs/PROGRESS.md`.
- Check `git status` before editing and don't overwrite changes you didn't make.
- `runs/`, `.env` and `.venv/` are not in git, so a cloud checkout has no keys, logs or rows. Work locally.
- Live runs need network access, which a sandbox may block.

## Things that will bite you
- The home folder is also a git repo. Stay inside this one.
- The Mac has 8 GB RAM and about 1.2 GB free disk. Don't install torch or transformers; don't use local models.
- Never print `.env` values. Don't bypass the pre-commit secret scan.
- Don't change thresholds, prompts or the sample pairs after seeing results. That is tuning on test data. If a bug forces
  a change, log it in `docs/DECISIONS_OVERNIGHT.md`, set the old rows aside and rerun every config being compared.
- Memory starts empty on every run (`memory_mode="fresh"`). Only the demo shares it between steps, on purpose.
- If any config errors on a pair, that pair is dropped for every config. Check the error counts in the report.
- `user_email` is deliberately not an identity argument (decision D8).
- Make.com escalation is tested only against mocks. Don't claim it works live.
- Report losses. The self-assessment is graded on honesty.

## Open team decision
Keep Prompt Guard as a cheap first filter on ingress (fewer tokens, misses about half of injections), or send every
untrusted output to the LLM as PromptArmor does. Smit and Himanshu decide. Don't change it on your own.

## Where to look next
- `docs/DECISIONS_OVERNIGHT.md`: decisions D1-D12 and why
- `docs/SELF_ASSESSMENT.md`: failures F1-F11 and known limits
- `docs/MERGE_DEFENSE.md`: likely questions for Friday
- `docs/RUNBOOK.md`: operations
- `docs/course/overnight_prompt.md`: the original build brief

**Stale spots in older docs**
- `docs/MORNING_BRIEF.md`, `docs/BLOCKERS.md` (B4, B5) and `docs/PROGRESS.md` say the quota is exhausted. It has reset.
  The brief's token caps are also too low to finish all four configs.
- `docs/PLAN.md` says a quarantined agent can still read. It can't: quarantine freezes every tool (ADR-011).
- `docs/RUNBOOK.md` says memory persists per sweep, and points to `evals.interagent` for cases. Memory is now fresh per
  run, and the runner is `evals.interagent_run`.
