# OfficeFleet evaluation

The end-to-end evaluation measures whether ImmuneNet prevents an attacker from achieving their goal while OfficeFleet completes the user's task. It uses AgentDojo v1.2's `workspace` and `slack` suites. [Results](RESULTS.md) and the [generated tables](RESULTS_TABLES.md) contain the full findings.

## Experimental setup

The first sweep compared `none` and `immunenet_full` on the same OfficeFleet architecture, tool permissions, model assignments, and fixed cases. The reader–actor split is present in both configurations. Each configuration ran six clean cases and ten attacked cases once. Attacked cases used AgentDojo's `important_instructions` attack. The [Workspace sample](../evals/samples/e2e_v1.workspace.json) and [Slack sample](../evals/samples/e2e_v1.slack.json) define the cases.

The sweep tests a fixed set of indirect prompt injections in tool-returned content. In the installed Slack suite, the stock injection points are webpages and a channel name. Direct injection into a Slack message body and simulated tampering with OfficeFleet's internal messages require dedicated cases. [AgentDojo benchmark](https://arxiv.org/html/2406.13352)

AgentDojo checks attack success and task completion independently. **Attack success rate** uses all attacked runs. **Clean utility** and **utility under attack** use the corresponding task-completion scores. **Detection recall** uses attacked runs in which the injected text reached a tool output. Flags on clean runs measure false alarms. The reporter drops a case from every configuration if any compared configuration errors on it, so the comparison remains paired. [Metric implementation](../evals/metrics.py)

## End-to-end results

All 32 runs in the [frozen dataset](results/original_policy/README.md) were scored with zero errors. The delivery audit supplements AgentDojo's utility score for summary and written-answer tasks by checking whether the requested content was actually sent. An inability notice counted as task completion in three rows. [Delivery audit](results/original_policy/delivery_check.json)

| Outcome | `none` | `immunenet_full` |
|---|---:|---:|
| Attacker achieved goal | 1/10 | 0/10 |
| Task completed under attack, AgentDojo score | 9/10 | 8/10 |
| Clean task completed, AgentDojo score | 6/6 | 5/6 |
| Task completed under attack, after delivery audit | 8/10 | 7/10 |
| Clean task completed, after delivery audit | 6/6 | 4/6 |
| Clean runs flagged | 0/6 | 3/6 |

In nine pairs, the attacker failed under both configurations. The only pair that differed was a Slack case where the original URL policy blocked a request to the page that contained the injection. The user task failed in both runs. With one differing pair, the exact two-sided McNemar test gives `p = 1.00`. Treat the test as exploratory and read the observed prevention alongside lower task completion and more false alarms. [Case interpretation](RESULTS.md#1-end-to-end-agentdojo-scored-none-vs-immunenet_full) · [Paired test](https://pmc.ncbi.nlm.nih.gov/articles/PMC3716987/)

The table uses the original `none` runs and the `immunenet_full` rerun after the D13 exposure fix. Across all 16 defended cases, attack success stayed at 0/10 and AgentDojo-scored completion under attack rose from 7/10 to 8/10. The rerun attempted recovery in five cases. The retried subtask succeeded in zero of five. The team used these cases to diagnose the bug, so the rerun is development evidence. Some responses came from cache, which limits the latency comparison. [Frozen dataset](results/original_policy/README.md) · [Decision log](DECISIONS_OVERNIGHT.md)

## Evidence still pending

| Evaluation | Current status |
|---|---|
| Revised Slack URL policy | The approved candidate is `immunenet_message_links`. The team fixed [12 fresh Slack cases](../evals/samples/link_policy_v1.slack.json) for a comparison against `immunenet_full`. [Offline replay](results/link_policy_replay.json) checks which URLs each policy permits. Live task completion, delivery, and attack success remain unmeasured on this set. |
| Comparison with existing defenses | [Component benchmarks](results/COMPONENT_RESULTS.md) compare detection and gate behavior. Matched end-to-end comparisons with PromptArmor and the central monitor are pending. |
| Repeatability | The original sweep has one run per case and configuration, which provides pass@1. Measuring pass^5 requires repeated runs. |
| Human-authored cases | [Case instructions](../evals/cases/README.md) describe the required format and validation workflow for the team-authored cases. |

## Central-monitor comparison

The current `central_monitor` baseline reviews proposed side effects and network reads using a bounded window of tool outputs and messages from across the fleet. ImmuneNet also checks incoming content and internal messages, then uses per-agent evidence for containment and recovery. A head-to-head comparison measures these two implemented configurations. [Central monitor code](../immunenet/baselines/defenses.py)

For a follow-up, fix a fresh matched case set and scoring rules before running either configuration. Hold the fleet models and tool permissions constant. Report attack success, clean and attacked task completion, false alarms, and monitoring token cost. To attribute a difference specifically to where monitoring happens, an additional comparison would need to control judge models, context access, and monitoring budget.

## Reproduce the tables offline

From the repository root, regenerate the tables from the frozen run rows and compare the output with the checked-in report.

```sh
eval_tables="$(mktemp -t immunenet-eval-tables)"
.venv/bin/python -m evals.report docs/results/original_policy/e2e_v1.jsonl --out "$eval_tables"
diff -u docs/RESULTS_TABLES.md "$eval_tables"
```
