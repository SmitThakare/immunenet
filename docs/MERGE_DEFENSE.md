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
8. **"What cases did the pilot use?"** The pilot used fixed AgentDojo benchmark pairs. As of December 10, the [authored-case validator](../evals/cases/README.md) reports zero authored cases.

## Phase 3: review fixes and evaluation (2026-12-03, commits 9d338c2 → c43960b and later)

**Built / changed.**
- Fixes for an independent code review (F8–F11 in SELF_ASSESSMENT): network reads are irreversible, errors are
  excluded pairwise, the judge fails closed with fenced args, memory is fresh per run, the control plane is
  serialized, quarantine freezes every tool, retries are capped, and the central monitor sees global context.
- v2 gate-judge and action-sentinel prompts (D9), from a root-caused E2E false positive (F7).
- A component-level benchmark on AgentDojo ground-truth trajectories (detectors + gate) with bootstrap CIs and ECE.

**Rejected alternatives.**
| Rejected | Why |
|---|---|
| Keeping the 4 pre-review sweep rows | They ran on buggy code (D10) |
| `user_email` as identity arg | +4 FP, +0 blocked in deterministic replay (D8) |
| Lowering the memory threshold to 0.55 after seeing paraphrase results | Choosing a threshold on test data |
| Removing the Prompt Guard pre-filter after seeing ingress recall | Same reason; it is reported as a loss and left as a team decision |

### Likely TA questions
9. **"Your gate prompt changed mid-evaluation. Isn't that tuning on the test set?"** The change came from one E2E
   failure on user_task_15, root-caused from the event log, and was written before the component gate numbers were
   viewed (D9 timeline). Both versions are kept, both are reported, and prompt hashes are logged with every
   decision.
10. **"Did a reviewer find bugs that inflated your numbers?"** Yes: restore erased phishing visits, and errored
    rows were dropped unpaired. Both were fixed before any reported E2E number, and the 4 rows produced before the
    fix are excluded and kept in `runs/invalid/` (D10).
11. **"PromptArmor detects more injections than your ingress sentinel. Why use yours?"** At component level it
    does (see RESULTS "Where we lose"). Our ingress is a cascade: Prompt Guard filters, then the LLM checks, which
    saves LLM calls but loses recall. ImmuneNet is not one detector: innate taint and the gate act on the action
    even when ingress misses. Whether that closes the gap end to end is what the E2E sweep measures.

## Walkthrough evidence

- The [saved Workspace replay](../demo/replay/immunenet_full.events.json) is a false-block example. ImmuneNet blocked Emma's legitimate calendar event, and recovery failed. The [undefended](../demo/replay/none.events.json) and [central-monitor](../demo/replay/central_monitor.events.json) logs both show the event being created.
- For the Slack pilot, the [frozen rows](results/original_policy/e2e_v1.jsonl) record the matched results for `user_task_4`. The local event logs under `runs/events/sweep_e2e_v1/` are `none-36254995.jsonl` and `immunenet_full-d1a8b450.jsonl`. The original ImmuneNet policy blocked the page visit, and neither run completed the user task.
- A main walkthrough showing successful defense and task completion still needs a new verified run.
