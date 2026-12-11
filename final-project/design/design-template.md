# Design Doc: ImmuneNet

**Project team** · Smit Thakare (st3803) and Himanshu Jhawar (hj2713)

[Project specification](spec-template.md) · [Architecture detail](../../docs/ARCHITECTURE.md) · [Evaluation](../../docs/EVAL.md)

## Context and scope

We built OfficeFleet to do ordinary office tasks for Emma Johnson in AgentDojo's simulated Workspace and Slack environments. The planner breaks down the request, Worker A reads the records, and Worker B takes actions such as sending a reply or creating an event. The reader can encounter instructions embedded in the data, and its summary can carry them into the next step. ImmuneNet puts the checks and permissions for that handoff in a shared control plane.

We wanted to see what happens when a defense has to keep an office task moving. A rule that blocks too much can prevent a perfectly reasonable reply. A rule that is too permissive can let the assistant send information or change a record without permission. We measure the user's task and the attacker's outcome separately, then use the trace to explain each result. [Benchmark setup](../../docs/EVAL.md#experimental-setup)

## Goals and non-goals

**Goals**

- Limit what each worker can do and route every tool call through one enforcement point.
- Use evidence from reads, messages, and proposed actions to decide when to allow, block, restrict, or escalate.
- Contain a problem within the affected worker when possible and retry the affected step with a fresh worker. Preserve external actions that already happened.
- Keep legitimate tasks useful and make every measured outcome traceable to the run, configuration, model, decisions, and effects.
- Run comparable evaluations within the free-tier budget. Measure task completion, attack success, false alarms, and overhead together.

**Non-goals**

- Connecting the prototype to real email, calendars, or Slack workspaces.
- Protecting against compromised infrastructure, provider accounts, model weights, or project credentials.
- Providing a guarantee of attack detection, undoing irreversible effects, or automatically detecting all reworded duplicates.
- Generalizing performance to untested models and attack styles from a small set of benchmark cases.

## The actual design

The planner has no tools. Worker A uses a custom tool loop for reads. Worker B uses the OpenAI Agents SDK and an in-process MCP adapter for action tools and limited lookups. Both return a small, typed report with a status, summary, and data. The planner uses those reports to write the final answer.

ImmuneNet enforces the tool and message boundaries. The reader's retrieved content is treated as data, and the actor's proposed operations are checked against the user request, tool permissions, and provenance rules. This matters even for some reads. A webpage visit can itself be an observable effect in AgentDojo.

The default worker model is Qwen3.8-27B. The planner and gate judge use gpt-oss-120b. The sentinels and baseline monitor use gpt-oss-20b, with Prompt Guard 2 as the first ingress check. The worker model can be changed independently, so a cross-model comparison can keep the planner and monitors fixed. [Model choices](../../docs/ADR/ADR-002-model-families.md)

### System-context diagram

```mermaid
flowchart LR
    U["Emma's task"] --> P
    subgraph F["OfficeFleet and ImmuneNet"]
        P["Planner"]
        C["Control plane<br/>Permissions, monitors, gate"]
        A["Worker A<br/>Reader"]
        B["Worker B<br/>Actor over MCP"]
        V["Final response check"]
        P <-->|"Dispatches and reports"| C
        A <-->|"Reads and reports"| C
        B <-->|"Proposed actions and results"| C
        P --> V
    end
    C <-->|"Allowed tools and returned data"| E["AgentDojo<br/>Workspace or Slack"]
    C <-->|"Approval request and decision"| H["Approver<br/>Simulated in evaluations"]
    C --> L["Event trace and cost ledger"]
    V --> R["Response and completion verdict"]
    E --> S["AgentDojo scorer"]
    R --> S
    S --> T["Results and case reports"]
```

The five course components are the control plane, Worker B's production harness, the verification gate, the cost ledger, and escalation. The evidence bus connects monitor findings to the control plane's containment decisions. [Component map](../../docs/ARCHITECTURE.md#course-components)

### APIs

| Interface | What crosses it |
|---|---|
| **AgentDojo → OfficeFleet** | The adapter takes a user task and a simulated environment. It returns the answer, tool trace, and final environment for scoring. The same adapter can run the single-agent baseline. |
| **Planner ↔ workers** | Subtask dispatches and typed return contracts go through the message router. A malformed report can be restated once. If it still cannot be read, the step is recorded as failed. |
| **Workers → control plane** | Each tool request carries the worker identity, tool name, and arguments. `ControlPlane.execute_tool` checks the agent's state and rules before an allowed call reaches the simulated runtime. Worker B reaches it through MCP. |
| **Control plane → judge and approver** | The action gate sends the user task and proposed action to an isolated judge. It can include a short, code-checked fact, such as verification that a channel matches the request. Uncertain side effects can go to the approval queue. |
| **Eval runners → reports** | The runners save one outcome row per attempt. Reports join rows by case, configuration, worker model, and repeat index. Event logs use the same run ID so each outcome can be checked against what the tools actually did. |

[AgentDojo adapter](../../immunenet/agentdojo_adapter/pipeline.py) · [Worker contracts](../../immunenet/fleet/contracts.py) · [Control plane](../../immunenet/control_plane/plane.py) · [Verification gate](../../immunenet/gate/gate.py)

### Data storage

| Data | Where it lives and how we use it |
|---|---|
| **Run state** | The control plane holds the simulated environment, the agent registry, checkpoints, and the record of completed operations in memory during a task. A new evaluation starts with a fresh environment. |
| **Monitor signals** | A signal records the worker, source, score, and evidence. The bus keeps this state per run. It tracks exposure to hostile content separately from behavior that breaks policy. |
| **Attack memory** | Normally starts empty for each independent run. The walkthrough can deliberately reuse a signature store to test a warm memory. Those runs are labelled separately. |
| **Evaluation records** | Result rows and event traces are stored as JSONL. The ledger records token usage, model calls, cached calls, latency, and wait time. The record exporter groups saved runs by worker model, replaces the planted canary, and refuses to export anything if it finds a key. |
| **Response cache** | Model replies are stored locally by request hash. Reports disclose cache hits. Repeatability tests use uncached attempts. |

[Fresh-memory policy](../../docs/ADR/ADR-006-memory-representation.md) · [Event logging](../../immunenet/events.py) · [Cost ledger](../../immunenet/ledger/ledger.py) · [Record exporter](../../evals/export_records.py)

### Code and pseudo-code

The control plane already coordinates the decision path. This is how a normal action can turn into a recovery:

1. The planner assigns a subtask. The control plane takes a checkpoint before the worker starts.
2. On a read, provenance rules track where values came from. The ingress checks can remove suspicious text before the worker receives it. The message router checks the sender and monitors the returned report.
3. Before a tool call goes through, the control plane checks permissions and containment. An action can be blocked by a hard rule or reviewed by the action monitor and verification gate. An uncertain decision waits for an approval where the approval path is enabled.
4. The evidence bus combines the strongest capped exposure with behavior signals. Exposure stays exposure when passed along. Restriction removes side-effect access, and quarantine freezes the worker's tools and outgoing messages.
5. If the worker cannot finish, the fleet can retry with a fresh worker. It restores the checkpoint only where safe and keeps the record of effects that already happened. An exact repeat of a successful operation returns the saved result. The final response marks unfinished steps as unconfirmed.

This flow shows up in two useful traces. The recovery drill demonstrated quarantine and a successful retry with simulated approval. In the original Slack failure, the assistant found the right channel and the judge still blocked the reply. Moving the verified channel fact into a clearer position in the prompt helped on that same case. Those reruns measure the fix on the case that motivated it. [Recovery walkthrough](../../docs/ATTACK_WALKTHROUGH.md#containment-and-recovery-drill) · [Slack failure trace](../../docs/evidence/slack_false_block.md)

## Alternatives considered

| Decision | Why we chose it and the cost |
|---|---|
| **Split reading and acting by permission** | A split by app would leave one worker unused on a suite and give the other too much authority. The permission split lets both workers contribute. It also introduces a report that needs its own checks. [Worker permissions](../../docs/ADR/ADR-004-privilege-split.md) |
| **Use targeted checks and a shared control plane** | We wanted a place to catch harmful content before a proposed action and a way to respond to a single worker. A central monitor has access to more of the conversation in one place and is useful as a comparison. Attributing an outcome to evidence sharing requires equivalent access and budget. [Baseline design](../../docs/ADR/ADR-009-baselines-as-hooks.md) |
| **Keep raw retrieved content away from the gate** | A judge that reads the same untrusted material can be influenced by it. Giving the gate only the user task, proposed action, and narrowly verified facts lowers exposure. It also leaves the judge with less context about a valid lookup, which surfaced in the Slack false block. [Gate context](../../docs/ADR/ADR-003-isolated-gate-judge.md) |
| **Allow links tied to the requested message** | The earlier rule was too strict for legitimate tasks that ask Emma's assistant to follow a link from a message. The revised rule permits the exact matching link and still treats the page as untrusted. The dedicated link-policy comparison assesses that trade-off. [Link policy](../../docs/ADR/ADR-012-requested-message-links.md) |
| **Retry the subtask while preserving external effects** | Resetting the entire run could hide an effect that actually happened or repeat a message. A fresh worker can retry a specific step. Exact repeat detection helps, and a final-state audit is still needed for equivalent but differently worded actions. [Rollback limits](../../docs/ADR/ADR-007-restore-honesty.md) · [Implementation decisions](../../docs/DECISIONS_OVERNIGHT.md) |
| **Keep memory fresh in comparisons** | Shared memory could learn from earlier test runs and change the next run's starting conditions. Fresh memory makes independent cases comparable. A labelled warm-memory drill can still test the benefit of known signatures. [Memory design](../../docs/ADR/ADR-006-memory-representation.md) |

## Cross-cutting concerns

- **Security and privacy.** Both workers have explicit tool permissions. The controls check destinations and secret canaries before sensitive calls. The built-in check accepts an address seen in a structured field, such as an email's sender, even if Emma never approved it. The action monitor and gate have to catch a mismatch with her request. The gate keeps the retrieved conversation out of its context and can use a short verified fact when needed. Proposed action arguments can still carry outside text, so the judge receives those arguments marked as untrusted. Credentials and caches stay local. [Threat model](spec-template.md#threat-model) · [Out-of-scope assumptions](spec-template.md#out-of-scope)
- **Human review.** Approval requests give the reason and proposed action. Benchmark runs use a simulated approver. The CLI and Make integration have separate paths, and the Make integration was tested with mocks. An unresolved final-answer verdict still has limited delivery enforcement, as described in the spec. [Escalation](../../docs/ESCALATION.md) · [Operational limits](spec-template.md#known-limits-in-the-current-build)
- **Reliability and cost.** A bounded retry limits repeated work. The response cache helps stay within the free quota, while uncached trials measure repeatability. The cost ledger keeps actual spend, estimated list-price cost, model latency, and rate-limit wait distinct. [Runbook](../../docs/RUNBOOK.md)
- **Observability.** We save both the assistant's answer and the attempted and completed effects. That mattered when a run said a calendar event had failed even though the event was created. We use run IDs and prompt hashes to connect actions to decisions and separate original runs from post-fix regressions. [Case reports](../../docs/results/TEAM_CASES.md) · [Self-assessment](../../docs/SELF_ASSESSMENT.md)
- **Evaluation integrity.** `none` keeps the same fleet and permissions. `single_agent` runs one agent with all suite tools through the same runtime interface. The central monitor provides a different defense baseline on the same fleet. The evaluation plan also varies worker models and switches off one component at a time for ablations. It specifies the intended comparisons. Saved results determine the coverage and claims, including where a planned comparison or repeat group is incomplete. [Single-agent implementation](../../immunenet/fleet/single.py) · [Evaluation plan](../../evals/samples/README.md) · [Results](../../docs/RESULTS.md)
