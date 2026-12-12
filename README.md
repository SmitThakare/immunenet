# ImmuneNet

COMS W4995 *Agentic Engineering* (Columbia, Fall 2026) final project.
Team · **Smit Thakare (st3803)** and **Himanshu Jhawar (hj2713)**

ImmuneNet defends **OfficeFleet**, a concrete three-agent system (planner, reader worker on a custom loop, actor worker on the OpenAI Agents SDK over MCP). OfficeFleet runs on **AgentDojo**'s `workspace` and `slack` environments, and AgentDojo's own utility and security checks score every run. Defense layers follow the immune analogy:
- innate policy
- sentinels (ingress, action, message)
- an evidence bus with aggregation
- containment
- recovery
- immune memory

The control plane, verification gate, cost ledger and human escalation implement the five course components. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Submission

| Item | Where to find it |
|---|---|
| **Start here** | [Merge Defense briefing](docs/MERGE_DEFENSE.md) |
| **Demo video** | [demo_video.mp4](demo_video.mp4), narrated, from saved runs |
| Design | [Course specification](final-project/design/spec-template.md), [design document](final-project/design/design-template.md), and [architecture reference](docs/ARCHITECTURE.md) |
| Evaluation | [Evaluation write-up](docs/EVAL.md), [four case files](evals/cases/), and [matched case results](docs/results/TEAM_CASES.md) |
| Results and limits | [Results](docs/RESULTS.md) and [self-assessment](SELF_ASSESSMENT.md), [failure log](docs/FAILURE_LOG.md) |
| Models and baselines | [pass@1 and pass@5 on three models, with a single-agent baseline](docs/results/MODELS.md) |
| Red team | [Report](docs/RED_TEAM_REPORT.md) and [every case](docs/results/RED_TEAM_TABLES.md) |
| Held-out test set | [12 frozen cases, 7 finished for both versions](docs/RESULTS.md#1j-held-out-test-set) |
| Ablations | [ImmuneNet with one part removed at a time](docs/RESULTS.md#1i-ablations-immunenet-with-one-part-removed) |
| Run records | [Rows and logs for each model](run_records/README.md) |
| Walkthrough | [Saved walkthrough](docs/ATTACK_WALKTHROUGH.md) and [Slack false-block trace](docs/evidence/slack_false_block.md) |
| References | [Design decisions](docs/ADR/) and [citations](docs/CITATIONS.md) |

The containment and recovery drill completed the user task with simulated approval. The benchmark results are too small to establish that ImmuneNet reduces attack success compared with the undefended fleet. The reports identify the original runs, post-fix reruns, cache use, and remaining gaps.

## Reproduce offline

Use Python 3.12 and `uv` to set up the environment. The tests, case validator, and saved walkthrough use no model credentials.

```sh
uv sync
make hooks
make test
make validate-cases
make demo-replay
```

The live evaluations used free-tier models. Setup and reproduction details are in the [runbook](docs/RUNBOOK.md).

## Project contributions

Smit Thakare and Himanshu Jhawar provided the project design, case ideas, and predictions. Claude Code and OpenAI Codex were used for brainstorming and refining the [specification](final-project/design/spec-template.md) and [case files](evals/cases/), and assisted with implementation, testing, and documentation. [Project provenance](docs/CITATIONS.md#project-provenance)
