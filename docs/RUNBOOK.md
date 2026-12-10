# Runbook

## Setup
1. `uv sync && make hooks`
2. `.env` needs `GROQ_API_KEY`. Optional: `GEMINI_API_KEY` (AI Studio key `AIza…`), `CEREBRAS_API_KEY`, `MISTRAL_API_KEY`, `OPENROUTER_API_KEY`, the Make keys. `ESCALATION_HMAC_SECRET` and `CANARY_SECRET` are generated.
3. Switch any role's model: `WORKER_MODEL=gemini:gemini-2.5-flash` (roles: WORKER, PLANNER, SENTINEL, JUDGE, MONITOR, GUARD).

## Everyday commands
| Goal | Command |
|---|---|
| Offline tests | `make test` (fast) / `make test-all` (adds the AgentDojo replay regression) |
| One live run | `make eval CONFIG=immunenet_message_links SUITE=workspace ARGS="--user-tasks user_task_15 --injection-tasks injection_task_4" OUT=runs/try.jsonl` |
| E2E sweep (resumable) | `make eval CONFIG=<cfg> SUITE=workspace ARGS="--pairs-file evals/samples/e2e_v1.workspace.json" OUT=runs/sweep_e2e_v1.jsonl` |
| pass^5 | add `ARGS="... --samples 5 --no-cache"` |
| Team cases | write JSON in `evals/cases/`, then `make validate-cases`; run with `python -m evals.interagent_run --config <cfg> --out runs/<name>.jsonl [--label L] [--samples 5 --no-cache]`. Rerun the same command to resume. Report: `python -m evals.case_report runs/<name>.jsonl --out docs/results/<NAME>.md`; for repeated samples use `python -m evals.report` instead |
| Readable trace of one run | `python -m scripts.trace_case runs/<name>.jsonl <run_id> --out docs/evidence/<name>.md --title "..."` |
| Component detection eval | `python -m evals.component_eval --suite workspace --out runs/component_workspace.jsonl` then `python -m evals.component_report runs/component_*.jsonl` |
| Tables and plots | `make report` (E2E) |
| Demo | `make demo-attack` (live) / `make demo-replay` (offline) |
| Traces | `make dashboard`, then open `dashboard/index.html`. Raw JSONL in `runs/events/<sweep>/<run_id>.jsonl` |

## Operations
- **Rate limits:** the client waits on 429s and never fails a run. If a wait is longer than a minute and `GROQ_API_KEY_2` is set, it switches to that key. A wait longer than 15 minutes with no other key raises `RateLimitDaily`, and the runner stops cleanly (exit 3). Rerun the same command later; it resumes.
- **Kill switch:** `ControlPlane.kill(reason)` blocks all further tools. The budget overrun (`budget_tokens`, default 400K per run) triggers an escalation and then the kill switch.
- **Escalation channels:** batch evals use `SimulatedHuman("deny_if_untrusted_arg")`. Interactive: `CLIChannel`. Make.com: `make make-provision`, then build the scenarios from `integrations/make/blueprints/` (module ids unverified), then `make make-test`.
- **Memory:** every evaluation run starts with empty memory. Only the demo carries memory from one step to the next, on purpose.
- **Logs:** each run writes `runs/events/<sweep>/<run_id>.jsonl` (signals, levels, containment, gate, escalations, recovery, SDK spans).

## Failure triage
- `utility=False` everywhere: check `answer` in the row and the `plan` event (planner JSON), then run with `--user-tasks` on one task.
- Sudden 400s from Groq `tool_use_failed`: the worker gets the error back and retries. Persistent failures show up as `step limit reached`.
- Gemini `API key not valid`: the key is not an AI Studio key or the API is disabled (BLOCKERS B1).
