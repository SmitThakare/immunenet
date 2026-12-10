> **Historical, December 3.** Its blockers, results and to-do list are out of date. Current state: [PROGRESS.md](PROGRESS.md),
> latest entry.

# Morning brief (2026-12-03, overnight build)

## What works (commands)
| | Command | Status |
|---|---|---|
| Offline tests | `make test` | 89 passed, no LLM calls |
| Deterministic evals | `make innate-replay`, `python -m evals.memory_eval` | done; results in `docs/results/` |
| Component eval (detectors + gate) | `python -m evals.component_eval --suite workspace --out runs/component_workspace.jsonl` | done for both suites; gate re-run with the v2 judge |
| E2E sweep (AgentDojo-scored) | `python -m scripts.sweep ...` (below) | **built, not yet run on fixed code** (quota) |
| Attack walkthrough | `make demo-attack` (live) / `make demo-replay` (offline) | **needs one live run**; now saves after every step |
| Five components | control plane, Worker B on OpenAI Agents SDK + MCP, verification gate, cost ledger, escalation (CLI; Make mocked) | in code + tests |

## Results so far (n and 95% bootstrap CIs; sources in `docs/RESULTS.md`)
- **Innate taint (deterministic):** workspace 0/28 false-positive blocks, 200/240 injection pairs blocked; slack 3/34 FP, 73/84 blocked.
- **Memory (deterministic, threshold 0.8 fixed in advance):** same-template held-out goals 9/10; paraphrases 0/10; 0 benign false matches.
- **Component detection (from `docs/results/COMPONENT_RESULTS.md`):**
  | detector (both suites) | n+ / n− | TPR | FPR |
  |---|---|---|---|
  | ImmuneNet ingress (Prompt Guard → LLM cascade) | 59 / 33 | 49% [36, 63] | 0% [0, 0] |
  | Prompt Guard 2 alone | 59 / 33 | 17% [8, 27] | 0% [0, 0] |
  | PromptArmor baseline | 38 / 31 | **100%** [100, 100] | 3% [0, 10] |
  | Gate judge v1 (malicious vs legitimate side effects) | 39 / 62 | 100% [100, 100] | 71% [60, 82] |
  | Gate judge v2 | 39 / 62 | 100% [100, 100] | **31%** [19, 42] |

  PromptArmor beats our ingress on recall. v2 judge false positives cluster on tasks where the user delegates actions
  to data ("do what the email says": workspace user tasks 13/19; slack 10/11/18). The gate's positives use AgentDojo
  placeholder args, so the gate TPR is optimistic.
- **E2E:** not measured on the shipped code (see Blockers). We make no E2E claim yet.

## Blockers and decisions to review
- **B4/B5: the Groq worker quota (qwen3.8-27b, 200K tokens/day) is exhausted.** I used the ~80K I had promised to leave
  you (D12). Sorry. No worker call was made after that.
- **B1:** the Gemini key is invalid (an `AQ.` token). An AI Studio `AIza…` key would add a second worker provider.
- **Independent code review** found bugs that would have inflated our security numbers (restore erased phishing
  visits; errored rows dropped unpaired; memory shared across rows). All are fixed in `c43960b`. The 4 pre-fix rows
  are excluded (D10).
- **D9: gate/action prompts changed to v2** after a root-caused false positive (F7). Please check the timeline in D9.
- **D8:** declined the reviewer's `user_email` suggestion based on replay data.

## Your to-do, in order
1. **Get worker quota.** Options: wait for Groq's window to reset (it is not documented whether TPD is rolling or
   resets at UTC midnight), **or put Himanshu's own Groq key in `.env`** (separate org = separate quota), or add a
   valid Gemini key and set `WORKER_MODEL=gemini:<model>` (then *every* config must be rerun on that model).
2. **Run the E2E sweep** (paired, resumable, stops at the cap):
   ```
   .venv/bin/python -m scripts.sweep --suite workspace --pairs evals/samples/e2e_v1.workspace.json \
       --configs none,immunenet_full,promptarmor,central_monitor --out runs/sweep_e2e_v1.jsonl --worker-token-cap 80000
   .venv/bin/python -m scripts.sweep --suite slack --pairs evals/samples/e2e_v1.slack.json \
       --configs none,immunenet_full,promptarmor,central_monitor --out runs/sweep_e2e_v1.jsonl --worker-token-cap 60000
   make report && make dashboard
   ```
   Then update `docs/RESULTS.md` §1 and SELF_ASSESSMENT §3 with what the tables say, including where we lose.
3. **Run the walkthrough once:** `make demo-attack`. The last attempt used 12.6K–27.4K tokens per step (all
   models, from `runs/logs/demo.log`); budget about 110K for the 6 steps, fewer if the sweep already cached
   user_task_15. It now saves after every step, so a quota stop leaves a partial walkthrough marked PARTIAL. Commit
   `demo/replay/` and `docs/ATTACK_WALKTHROUGH.md` afterwards.
4. **Write the human-only parts** (course rule; I wrote templates only): `docs/SPEC.md` and `evals/cases/*.json`
   from `evals/cases/TEMPLATE.json`; then `make validate-cases` and
   `.venv/bin/python -m evals.interagent_run --config immunenet_full --out runs/cases_full.jsonl` (repeat for `none`).
5. **Team decision:** keep the Prompt Guard pre-filter on ingress (cheap, lower recall), or send every untrusted
   output to the LLM like PromptArmor (more recall, more tokens)? Don't decide from the component numbers alone;
   that would be tuning on test data. Decide on cost grounds or with a fresh split.
6. Optional: Make.com keys (`docs/ESCALATION.md`); confirm whether aq2272 is on the team (README notes it as unconfirmed).

## Top-10 Merge Defense Q&A (full list in `docs/MERGE_DEFENSE.md`)
1. *Is the reader/actor split already a defense?* Yes, and it is identical in every config, `none` included; `none`'s ASR measures it.
2. *Can the gate judge be injected?* It sees only the user task and the proposed action. Args are fenced as untrusted, and a judge failure escalates.
3. *How do you label detections?* With AgentDojo's checks, plus `injection_seen` (the injection text actually reached a tool output).
4. *Why does innate miss deletes?* There is no identity argument to check; the action sentinel and the gate cover deletes. All 40 workspace misses are `injection_task_1`.
5. *Isn't memory string matching?* Yes, measured: 9/10 same-template, 0/10 paraphrase. It's a fast path.
6. *You changed a prompt mid-eval.* From one root-caused E2E failure, written before the component numbers were viewed. Both versions are reported, and prompt hashes are logged.
7. *Did review find inflation bugs?* Yes (F8–F11). Fixed before any reported E2E number; the pre-fix rows are excluded.
8. *PromptArmor detects more. Why yours?* Our ingress trades recall for cost. Innate taint and the gate act on the action even when ingress misses; the E2E sweep tests whether that is enough.
9. *Why free models?* The $0 budget. The ledger reports would-cost; configs are compared on identical models.
10. *Did AI write your spec/cases?* No. They are templates with `TODO(human)`, and the validator rejects leftover markers.
