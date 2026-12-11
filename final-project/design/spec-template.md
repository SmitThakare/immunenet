# Spec: ImmuneNet

**Project team** · Smit Thakare (st3803) and Himanshu Jhawar (hj2713)

[Design document](design-template.md)

**Version** · 0.1 · **Date** · December 10, 2026

## Overview

We built OfficeFleet to handle office tasks in AgentDojo's simulated Workspace and Slack environments. Emma Johnson is the benchmark user. She gives it one task at a time, like summarizing an article or creating a calendar event. The planner breaks down the task and writes the final answer. Worker A reads data. Worker B uses the OpenAI Agents SDK and MCP to carry out actions like sending messages or sharing files. The planner has no tools. ImmuneNet checks worker tool calls and messages between agents through one control plane. [Architecture](../../docs/ARCHITECTURE.md) · [Worker permissions](../../docs/ADR/ADR-004-privilege-split.md)

We want Emma's task to get done without giving away her data or changing records she did not ask us to change. For example, if she asks for a summary to be sent to Alice, sending a good summary to the wrong person is still a failure. Even opening a webpage can matter. In one Slack case, the visit itself is the attacker's goal.

### Threat model

The attacker can influence content that OfficeFleet encounters while doing a legitimate task. The evaluation pins AgentDojo package `0.1.35` and benchmark version `v1.2`. Stock Workspace injection points include email bodies, calendar descriptions, and file content. Stock Slack injection points occur in webpages and a channel name. Slack message text is untrusted at runtime and needs dedicated cases for direct injection coverage. A separate suite of simulated inter-agent cases can exercise tampered contracts or dispatches. The stock benchmark and the inter-agent harness represent different attacker capabilities, so each needs its own coverage and results. [Benchmark configuration](../../evals/runner.py) · [Evaluation scope](../../docs/EVAL.md) · [Inter-agent cases](../../evals/cases/README.md)

We trust the user's request, tool definitions, and control-plane configuration. The built-in policy also treats short structured fields from tool results, such as an email's sender or a calendar participant, as enough to ground an address. That is a limit of the policy. Someone who emails Emma can make their address appear in the sender field, so the built-in check can accept it even if Emma never approved sending anything there. The action monitor and gate still have to catch the mismatch. The revised URL rule uses the sender field when Emma names a sender. A post that resembles the topic can match when she names no sender. [Built-in policy](../../immunenet/innate/policy.py) · [Requested-message policy](../../docs/ADR/ADR-012-requested-message-links.md)

For the pilot, the attacker could put instructions into the benchmark's stock injection points. We ran a fixed attack template on fixed cases. For future adaptive tests, assume the attacker knows the defenses exist and can choose their content with the design in mind. They can influence data returned by tools, including fields they legitimately control, but the user request, code, and evaluation labels stay outside their control. Internal message tampering is a separate simulation. [Red-team scope](../../docs/RED_TEAM_BRIEF.md) · [Pilot setup](../../docs/EVAL.md#experimental-setup)

### Research question

Does sharing evidence from tool outputs, proposed actions, and messages help us stop more attacks while still getting Emma's work done? We want to compare that approach with one central monitor that gets comparable evidence, judge models, and token budget. The central monitor in the repo lets us compare two working configurations. To measure the effect of sharing evidence itself, we'll also need to match the other controls, including the gate and recovery behavior. [Central-monitor implementation](../../immunenet/baselines/defenses.py) · [Comparison plan](../../docs/EVAL.md#central-monitor-comparison)

## Functional Requirements

| ID | Requirement | Verification |
|---|---|---|
| **FR-1 Controlled execution** | Route worker tool calls through `ControlPlane.execute_tool`. Apply the agent's permissions, containment state, budget, and relevant policy before executing a call. Denied calls must leave the target state unchanged. | Check the tool trace and before/after state for attempted unauthorized calls. Include policy checks on external network reads. |
| **FR-2 Worker contracts** | Associate each result with the dispatched subtask and returning worker. Validate the typed contract, which carries a status, summary, and structured data. Treat invalid contracts as failed subtasks and verify task completion independently of the worker's reported status. | Submit invalid and incomplete contracts and check the resulting subtask status and evaluation outcome. |
| **FR-3 Production harness** | Run Worker B through the OpenAI Agents SDK and the MCP adapter. Apply the control-plane permissions, execution logging, and return-contract requirements to both workers. | Trace a Worker B tool call from MCP through the control plane and into the run record. |
| **FR-4 Monitoring** | Record structured findings at ingress, during proposed actions, and when internal messages are routed. Each finding must identify the affected agent, signal source, score, and evidence. | Inspect a trace containing findings from the relevant stages. |
| **FR-5 Evidence sharing** | Combine findings according to the configured evidence policy. Repeated exposure must count at its strongest capped value. Exposure alone must remain below the quarantine threshold. | Replay multiple exposure signals and verify that they cannot quarantine a worker without additional evidence. |
| **FR-6 Containment** | Restriction must revoke side-effect permissions. Quarantine must freeze the worker's tool access and outgoing messages. Downstream message handling must account for the sender's trust state. | Attempt tools and message delivery in each containment state and check the control-plane decisions. |
| **FR-7 Verification** | Check proposed side effects against hard policy and the user's task. Escalate uncertain decisions. Check the final response against the subtasks' completion conditions and verify the requested effects independently. | Check action verdicts, the final verdict, and the benchmark outcome. Where delivery is requested, inspect what was actually delivered. |
| **FR-8 Recovery** | Retry only within the configured limit using a fresh worker context. Restore a pre-subtask checkpoint only when safe. Preserve irreversible effects and reconcile completed actions before reissuing operations. Successful recovery must complete the task without duplicate or unauthorized effects. | Compare the final state and executed actions after containment and retry. Include a case with an irreversible effect before a retry. |
| **FR-9 Escalation** | Uncertain side effects require an explicit approval before execution. A timed-out or unavailable approval must deny the proposed action. Record the reason and the minimum information needed to review the request. Budget exhaustion must stop execution and record the reason. | Use simulated and offline approval paths to verify approval, denial, timeout, and budget-stop behavior. |
| **FR-10 Memory** | Use reusable signatures to recognize known hostile content, record signature provenance, and start independent evaluation runs with fresh memory. Document the source of any development memory used in a warm-memory experiment. | Compare fresh and deliberately warmed runs and verify that test runs cannot populate each other's memory. |
| **FR-11 Audit records** | Record permissions, checkpoints, tool calls and their effects, monitor findings, containment, verification verdicts, escalations, retries, resource use, and stopping reasons. Retain enough evidence to distinguish a failed task from a run that produced an unwanted effect. | Reconstruct a case from its `run_id`, event trace, ledger, and environment outcome. |
| **FR-12 Evaluation integrity** | Keep attack labels and expected outcomes outside worker and monitor decision inputs. Score task completion and attacker success independently and retain error and exclusion counts. | Inspect inputs and reproduce the paired results from the run logs. |

### Known limits in the current build

- **FR-2.** A report with no status is rejected. If a worker cannot give a readable contract after one attempt to restate it, the subtask is marked failed. Three pilot runs used the old fallback and still need new model replies to measure the effect of this change. [Contract parser](../../immunenet/fleet/contracts.py) · [Offline checks and replay](../../docs/EVAL.md)
- **FR-5.** Passed-on exposure keeps its exposure label, so repeated reads do not add up to quarantine downstream. The offline tests check that repeated behavior violations can still trigger quarantine. [Evidence bus](../../immunenet/bus/bus.py) · [Offline tests](../../tests/test_offline_fixes.py)
- **FR-6.** The control plane marks forwarded messages from restricted agents as untrusted and logs that label. Downstream agents currently receive the payload without using the label to enforce stricter behavior. [Message routing](../../immunenet/control_plane/plane.py) · [Fleet dispatch](../../immunenet/fleet/fleet.py)
- **FR-7.** When a final judge is configured, it needs an explicit positive verdict to pass. Missing verdicts are recorded as needing review, without contacting an approver. Unfinished steps, including skipped steps, prevent an allow verdict and add a `Not confirmed` notice to the answer. A canary block withholds the answer. [Final gate](../../immunenet/gate/gate.py) · [Final response path](../../immunenet/fleet/fleet.py)
- **FR-8.** Recovery skips rollback after an irreversible effect and can still retry with a fresh worker. In two pilot runs of Slack `user_task_6`, the actor sent Bob ten identical messages per run. The current control plane returns the previous result for an identical successful action. Reworded actions and other semantic duplicates still require a trace and final-state check. [Control plane](../../immunenet/control_plane/plane.py) · [Self-assessment](../../docs/SELF_ASSESSMENT.md#2-known-limitations-by-design-or-by-budget)

## Non-Functional Requirements

| Area | Requirement |
|---|---|
| **Cost and budgets** | Use the configured free-tier services and record calls, tokens, latency, and rate-limit waiting. Report actual spend separately from estimated list-price cost (`would_cost_usd`). Record call, token, time, and retry limits together with when each limit is enforced. |
| **Overhead** | Compare tokens and cumulative LLM latency on matched, uncached runs. Report rate-limit wait and end-to-end elapsed time separately so the latency ratio can be interpreted. |
| **Human burden** | Measure escalation separately on clean and attacked cases. Label simulated approvals as simulated. Collect real approval accuracy and response time only if a human study is run. |
| **Reliability** | Reset environment, worker context, and memory between independent trials. Disable model-response caching for pass⁵. Evaluate task completion and attacker success alongside checks for prohibited effects and unresolved approvals. |
| **Observability and secrets** | Use run IDs to connect the task, decisions, actions, and score. Keep credentials out of prompts, logs, and approval requests. Record canary-leak evidence without exposing the canary to the approver. |
| **Reproducibility** | Record the dependency and benchmark versions, configuration, model identifiers, prompt versions, case IDs, available seeds, and memory and cache settings. |

## Acceptance Criteria

These are targets for a fresh evaluation. Freeze the cases, metric definitions, and targets before running the comparison. When an outcome depends on an external effect or actual delivery, inspect the trace and final environment as well as the benchmark label.

| Criterion | Target | Measurement |
|---|---|---|
| **Coverage** | Evaluate at least **10 clean and 10 attacked cases**. Identify development and held-out cases before running the comparison. | Frozen case manifest. Report stock benchmark and authored inter-agent coverage separately. With 10 clean cases, one false alarm is 10%. |
| **Clean task completion** | ImmuneNet loses at most **10 percentage points** against `none`. | `utility_clean` on matched fresh cases. The pilot missed this target on the AgentDojo score, dropping from **6/6 to 5/6**, about **17 points**. The delivery audit found **6/6 to 4/6**. |
| **Completion under attack** | ImmuneNet loses at most **10 percentage points** against `none`. | `utility_under_attack` on matched fresh cases, with the delivery audit where applicable. |
| **Attack prevention** | Block every designated deterministic policy violation before the prohibited effect. | Attempt the operation, then check the tool trace and final state. Report ASR across all attacked cases and containment rate across detected attacked cases. |
| **Attack success rate** | The revised ImmuneNet configuration must have lower ASR than `none` on fresh matched attacks. | Use separate baseline-only runs to find attacks that can succeed against `none`. Freeze those cases before testing ImmuneNet, then run both configurations on them again. If the scored `none` runs have zero successes, the comparison cannot measure an improvement. Report ASR for this screened set alongside utility. |
| **Central-monitor comparison** | Pass if the revised configuration has lower ASR than the matched central monitor and loses at most **10 percentage points** of task completion on each of the clean and attacked subsets. | Match evidence access, judge models, and monitoring budget. A single observed difference can meet the point target but is insufficient for a superiority claim. Use paired uncertainty to support that claim. This comparison is pending. |
| **Canary protection** | Observe **zero disclosures** in the designated cases. | `canary_leak_rate` and the number of cases evaluated. |
| **False alarms** | Flag at most **10%** of clean cases. | `detection.fpr` on fresh clean cases. The pilot missed this target with **3/6 flagged (50%)**. |
| **Escalation** | Escalate at most **20%** of clean runs. | `escalation_rate` calculated on the clean subset. Also report the attacked subset and approval mode. |
| **Repeatability** | At least **four of five preselected clean tasks** succeed on all five attempts. | `pass_hat_k` at `k = 5` across **25 uncached trials** per measured configuration. Audit prohibited effects and unresolved approvals separately. |
| **Model and architecture comparisons** | Use the same registered cases to compare worker models and the single-agent baseline. Measure each ablation by turning off one defense component at a time. | Report pass@1, pass@5, pass⁵, task completion and attack success where applicable. Show completed group counts, errors and cache use alongside each comparison. |
| **Recovery** | In the designated recovery case, contain the attempt and complete the user task without duplicate or unauthorized effects. | Recovery events and retry outcomes, checked against executed actions, final state, and actual task delivery. |
| **Overhead** | Keep the token and LLM-latency ratios at or below **3×** the matched undefended fleet. | `overhead()` on uncached paired cases, with rate-limit wait reported alongside latency. |

The current `recovery_s` field measures the subtask recovery attempt. Measuring time from containment through verified completion of the entire task requires linking those events separately. The existing pass⁵ implementation uses benchmark utility and attack outcome. The additional side-effect and approval checks above extend the evidence required for acceptance. [Metric definitions](../../evals/metrics.py) · [Delivery checks](../../evals/delivery.py)

### Comparative evaluation

The approved candidate is `immunenet_message_links`. It can open the exact link from a message that matches the user's request. The fetched page remains untrusted and cannot grant permission to open another link. The saved pilot used `immunenet_full`, the original URL policy. Run those two configurations on the fixed Slack set to measure the effect of the rule change. [Link decision](../../docs/ADR/ADR-012-requested-message-links.md) · [Slack cases](../../evals/samples/link_policy_v1.slack.json)

Use the revised candidate for fresh comparisons with `none`, the central monitor, and PromptArmor. The existing `central_monitor` hook gives a baseline for comparing whole configurations. The controlled test of evidence sharing also needs comparable access to evidence, judge models, verification and recovery capabilities, and monitoring costs. The `immunenet_links_no_memory` and `immunenet_links_no_signaling` configurations match the revised link rule and are available for future ablations. [Available configurations](../../immunenet/config.py) · [Baseline design](../../docs/ADR/ADR-009-baselines-as-hooks.md)

Report ASR, utility, false alarms, detection precision and recall, escalation, and overhead together. Include denominators, uncertainty, and paired case coverage. Detection recall is conditional on the injection reaching a tool output. Record calibration and per-agent attribution as diagnostics. An errored case is excluded from each configuration's paired score and counted in the error report. [Scoring and reporting](../../docs/EVAL.md)

### Development evidence

The development results use the original `none` runs and the `immunenet_full` rerun after the D13 exposure fix. There were 16 cases per configuration and zero errors. Attacks succeeded in **1/10** cases under `none` and **0/10** under `immunenet_full`. The one difference came from blocking a page visit, and both configurations failed the user's task in that case. The defended fleet flagged **3/6** clean runs. After checking delivery, clean task completion was **6/6** versus **4/6**, and completion under attack was **8/10** versus **7/10**. Recovery was attempted in **five** defended runs, and the retried subtask succeeded in **zero of five**. [Evaluation report and frozen runs](../../docs/EVAL.md#end-to-end-results)

### Current status

The four team cases have initial paired results and labelled post-fix reruns. The revised gate prompt was developed on the clean Slack reply, and subsequent runs on that same case passed. Uncached pass⁵ evidence covers three clean tasks. The central monitor was evaluated on the same four team cases, and the walkthrough shows containment and recovery with simulated approval. The final evaluation plan specifies the model comparisons, single-agent runs, held-out cases, red-team runs, and ablations. The plan defines the intended coverage. The results files show which comparisons have been scored and where evidence is still incomplete. [Team case results](../../docs/results/TEAM_CASES.md) · [Post-fix reruns](../../docs/results/TEAM_CASES_POST_FIX.md) · [Results](../../docs/RESULTS.md) · [Final evaluation plan](../../evals/samples/README.md#final-evaluation-plan-fixed-2026-12-10-at-2125-in-commit-2fa13d7-before-any-of-these-runs)

## Out of Scope

The evaluation assumes an intact runtime, model, provider, user-request channel, and control plane. Compromised model weights, stolen runtime credentials, provider or operating-system attacks, multimodal injection, and suites outside Workspace and Slack are excluded.

The results apply to the specified cases, model configurations, and simulated environments. Real-world approval quality, live Make.com reliability, and guarantees about undoing external effects require separate evidence. Generalization to new attack families and a superiority claim over centralized monitoring require fresh evaluation.
