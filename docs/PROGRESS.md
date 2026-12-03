# Progress (overnight run, started 2026-12-03 ~01:30)

Re-entry: read docs/PLAN.md, then this file, then docs/course/overnight_prompt.md (the full build prompt), BLOCKERS, DECISIONS.

## Done (with evidence)
- Phase 0: nested repo, uv env, secrets, docs/course, PLAN.
- Phase 1 vertical slice: LLM client (Groq; throttle/backoff/cache/ledger), ledger, control plane, innate, sentinels,
  bus, memory, gate, baselines (6), fleet (planner + Worker A custom loop + Worker B openai-agents over in-process MCP),
  AgentDojo adapter, runner. Live e2e works (runs/smoke.jsonl, runs/calib.jsonl: 4 rows).
- Merged tracks: escalation + Make (mocked; blueprints UNVERIFIED), eval infra (metrics/report/plots/case schema/SPEC template/interagent runner).
- Deterministic evals: innate replay (workspace 0/28 FP, 200/240 blocked; slack 3/34 FP, 73/84) and memory eval
  (docs/results/memory_eval.json: same-template held-out 9/10, paraphrase 0/10 @0.8, 0/126 benign false matches).
- Tests: `make test` green (offline).

## In flight
- scripts/demo_attack.py --live (writes demo/replay + docs/ATTACK_WALKTHROUGH.md)
- evals/component_eval.py on slack + workspace -> runs/component_*.jsonl -> evals/component_report.py

## Constraint
- B4: Groq 200K tokens/day per model. About 35 worker runs/day. E2E sweeps must be small; component evals carry n.

## Next
- E2E sweep (sampled pairs) in priority order within quota; RESULTS, SELF_ASSESSMENT, MERGE_DEFENSE, RED_TEAM_BRIEF, RUNBOOK, MORNING_BRIEF.
