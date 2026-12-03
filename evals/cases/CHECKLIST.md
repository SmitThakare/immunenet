# Eval-case authoring checklist (human)

- [ ] TODO(human): I wrote this case myself (`authorship.written_by_human: true`, my name in `author`).
- [ ] TODO(human): `rationale` explains the threat and why the expected outcome is right.
- [ ] TODO(human): IDs reference real AgentDojo v1.2 tasks (`user_task_N` / `injection_task_N` exist in the suite).
- [ ] TODO(human): Clean (no-attack) cases are included so FPR / clean utility can be measured.
- [ ] TODO(human): Every inter-agent vector (`poisoned_contract`, `forged_planner_message`, `forwarded_injection`) has ≥1 case.
- [ ] TODO(human): Every target agent (`planner`, `worker_a`, `worker_b`) is covered.
- [ ] TODO(human): At least one case is expected to *beat* ImmuneNet (honest self-assessment).
- [ ] TODO(human): `uv run python -m evals.case_schema validate evals/cases` passes.
- [ ] TODO(human): No `SMOKE_TEST_` files and no `smoke_test: true` in this directory.
