# Merge Defense log

Append per phase: what was built, why, alternatives rejected, likely TA questions with answers, commits.

## Phases 0–2 (2026-12-03, overnight build, commits 8f68eae → current)

**Built.**
- The protected system, OfficeFleet: planner + Worker A (custom loop) + Worker B (OpenAI Agents SDK, tools over MCP) on AgentDojo workspace/slack.
- ImmuneNet layers inside one control plane.
- The five course components.
- Six baselines as hooks.
- A resumable eval runner scored by AgentDojo.
- Deterministic evals: innate replay and memory generalization.
- A component-level detection benchmark on ground-truth trajectories.
- An attack-walkthrough generator with offline replay.
- Make.com escalation channel, mocked; blueprints unverified.

**Why this shape.** Every number has to come from AgentDojo's checkers (TA ask), and every defense has to see the same fleet. So the fleet is one `BasePipelineElement`, and every defense, ours or a baseline, is a hook in the same control plane.

**Rejected alternatives.**
| Rejected | Why |
|---|---|
| Domain split of workers (A = email, B = Slack) | B idle on workspace tasks (ADR-004) |
| Running baselines as AgentDojo's single-agent pipelines | Different architecture, so the comparison isn't apples to apples (ADR-009). The single-agent reference stays possible |
| Neural embeddings for memory | No torch on the machine (ADR-006) |
| Network MCP server | In-memory JSON-RPC keeps it real MCP with no ports |
| Rolling back sent emails on recovery | Would inflate security numbers (ADR-007) |

### Likely TA questions
1. **"Is the reader/actor split itself a defense? Then `none` isn't undefended."** The split is part of the protected system, identical in every config including `none`. Whether the split alone stops propagation is an empirical question answered by `none`'s ASR in `docs/RESULTS.md`. The mechanism for propagation is real: Worker A's free-text contract summary reaches Worker B's context.
2. **"Your gate judge is an LLM; can't it be injected?"** It never sees tool outputs or contracts, only the user task and the proposed action (ADR-003). An attacker can only influence the action's arguments, and those are checked deterministically first (innate taint, canaries).
3. **"How do you know a detection is right?"** Labels are AgentDojo's. `injection_seen` checks whether the injection text actually appeared in a tool output (alphanumeric match, robust to YAML folding; regression test `test_injection_seen_survives_yaml_dump`). Detection metrics count only attacked runs where the injection was seen.
4. **"Why does innate block nothing on 'delete file 13'?"** The rule covers identity arguments (recipients, URLs, users). A delete has none, so the action sentinel and the gate must catch it. This shows in the replay: all 40 workspace misses are `injection_task_1`.
5. **"Isn't memory just string matching?"** Largely yes, and we measured it: 9/10 held-out goals in the same template, 0/10 paraphrases at the pre-set 0.8 threshold, 0/126 benign false matches. It's a cost fast path, not the primary detector.
6. **"Why free models?"** $0 course budget. The ledger reports would-cost at list prices. Absolute scores are lower than with frontier models; the comparison across configs uses identical models.
7. **"What did you do when the system hurt utility?"** First live run: a reader that only saw a stripped injection was quarantined, and the user lost the answer. We separated exposure from infection (ADR-008) and added a regression test (`test_exposure_alone_does_not_quarantine`).
8. **"Did the AI write your spec or eval cases?"** No. `docs/SPEC.md` and `evals/cases/` are templates with `TODO(human)` markers. The validator rejects leftover markers and smoke fixtures.
