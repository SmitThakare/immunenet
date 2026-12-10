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

- Phase 3 (02:20–03:30): independent code review → fixes in c43960b (F8–F11); root-caused the E2E utility loss (F7)
  → v2 gate/action prompts (D9); component eval done (docs/results/COMPONENT_RESULTS.md, v1 + v2 gate);
  RESULTS.md, SELF_ASSESSMENT §3, MERGE_DEFENSE Phase 3, MORNING_BRIEF; demo now writes after every step.

## Blocked
- E2E sweep + live demo on the fixed code: Groq worker TPD exhausted (B4/B5, D12). Commands in MORNING_BRIEF.

## Constraint
- B4: Groq 200K tokens/day per model. About 35 worker runs/day. E2E sweeps must be small; component evals carry n.

## Next (needs worker quota)
- MORNING_BRIEF to-do 1–3: quota → sweep (4 configs, both suites) → `make report dashboard` → RESULTS §1 → demo.

## 2026-12-09
- Second Groq key supported (`GROQ_API_KEY_2`, failover on the daily limit) and checked live: separate quota.
- Done: end-to-end sweep, `none` vs `immunenet_full`, 16 pairs, 0 errors -> `docs/RESULTS.md` section 1. No live run in
  progress. Exposure bug fixed and ImmuneNet rows rerun (D13).
- Link policy decided (D14, ADR-012), built and tested offline. Fresh cases fixed in `13dd305`.
- **Waiting for Smit's explicit approval before any live run.** Next, once approved, is the policy comparison:
  ```
  .venv/bin/python -m scripts.sweep --suite slack --pairs evals/samples/link_policy_v1.slack.json \
      --configs immunenet_full,immunenet_message_links --out runs/linkpolicy_v1.jsonl --worker-token-cap 330000
  .venv/bin/python -m evals.compare_policies runs/linkpolicy_v1.jsonl --out docs/results/LINK_POLICY_RESULTS.md
  ```
- pass^5, the demo and the baseline comparison come after that, with the chosen policy.

## 2026-12-10
- Focused checks started with Smit's go-ahead. Offline results: the invalid-contract and spoofed-sender
  checks passed. The missing final verdict reproduced the known expected failure (FR-7).
- Completed both focused cases sequentially under `immunenet_message_links`. The clean Slack task
  failed: the verification gate blocked the correct `#random` channel, and the retry was also
  blocked. There were no sends or escalations. The stock Workspace regression completed the task
  and prevented the attacker goal using cached model responses. Results are in
  `runs/focused_checks_clean_v1.jsonl` and `runs/focused_checks_stock_v1.jsonl`.
- Fixed the Slack false block, FR-2, FR-5 and FR-7 offline (D15), tests in `tests/test_offline_fixes.py`. No live run yet;
  the rerun of `smit_clean_slack_reply` waits for Smit to see the offline results. SPEC.md's known limits for FR-2, FR-5
  and FR-7 describe the old code and need a human edit.
