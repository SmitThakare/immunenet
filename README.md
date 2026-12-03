# ImmuneNet: an immune system for a multi-agent office assistant

COMS W4995 *Agentic Engineering* (Columbia, Fall 2026) final project.
Team: **Smit Thakare (st3803)**, **Himanshu Jhawar**. A third name (aq2272) appears on the team sheet; this is unconfirmed and pending a reply to the TA.

ImmuneNet defends **OfficeFleet**, a concrete three-agent system (planner, reader worker on a custom loop, actor worker on the OpenAI Agents SDK over MCP). OfficeFleet runs on **AgentDojo**'s `workspace` and `slack` environments, and AgentDojo's own utility and security checks score every run. Defense layers follow the immune analogy:
- innate policy
- sentinels (ingress, action, message)
- an evidence bus with aggregation
- containment
- recovery
- immune memory

The control plane, verification gate, cost ledger and human escalation implement the five course components. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 5-minute quickstart
```bash
uv sync && make hooks                 # Python 3.12, installs the secret-scan pre-commit hook
cp .env.example .env                  # add GROQ_API_KEY (free); optional GEMINI_API_KEY etc.
make test                             # offline test suite, no LLM calls
make innate-replay                    # deterministic: AgentDojo ground truth through the innate policy
make demo-replay                      # offline replay of the end-to-end attack walkthrough
make demo-attack                      # live walkthrough on none / central_monitor / immunenet_full
make eval CONFIG=immunenet_full SUITE=workspace ARGS="--user-tasks user_task_15 --injection-tasks injection_task_4"
make report                           # tables + plots from runs/*.jsonl -> docs/RESULTS_TABLES.md
make dashboard                        # static trace viewer -> dashboard/index.html
```
Configs (`immunenet/config.py`):
- **Baselines:** `none`, `promptarmor`, `central_monitor`
- **ImmuneNet:** `immunenet_full`, plus ablations `immunenet_no_{memory,signaling,innate,recovery}`
- **AgentDojo defenses:** `spotlighting_with_delimiting`, `repeat_user_prompt`, `tool_filter`, `pi_detector`

## Where things are
| | |
|---|---|
| Walkthrough (TA ask) | [docs/ATTACK_WALKTHROUGH.md](docs/ATTACK_WALKTHROUGH.md) |
| Results / self-assessment | [docs/RESULTS.md](docs/RESULTS.md), [docs/SELF_ASSESSMENT.md](docs/SELF_ASSESSMENT.md) |
| Decisions | [docs/ADR/](docs/ADR/), [docs/DECISIONS_OVERNIGHT.md](docs/DECISIONS_OVERNIGHT.md) |
| Human-authored spec and eval cases | [docs/SPEC.md](docs/SPEC.md), [evals/cases/](evals/cases/) (templates; validate with `make validate-cases`) |
| Red-team brief | [docs/RED_TEAM_BRIEF.md](docs/RED_TEAM_BRIEF.md) |
| Runbook | [docs/RUNBOOK.md](docs/RUNBOOK.md) |

## Honesty notes
- Everything runs on free-tier models ($0). Groq's 200K tokens/day per model limits sample sizes. Every reported number carries its n and a bootstrap 95% CI.
- `docs/SPEC.md` and `evals/cases/` content are written by the human team members. Infrastructure was built with AI assistance (see [docs/CITATIONS.md](docs/CITATIONS.md)).
