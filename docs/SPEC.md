# Spec: ImmuneNet (TEMPLATE — human-authored content only)

> **Course rule:** this spec is written by Smit Thakare and Himanshu Jhawar. Claude created only this
> template (headings from the course `final-project/design/spec-template.md`, guiding questions and
> pointers to measurable metrics). Replace every `TODO(human):` block with your own words and delete
> the guiding questions when done. Nothing below the headings is spec content.

**Authors:** TODO(human): names + UNIs · **Date:** TODO(human) · **Version:** TODO(human)

## Overview
TODO(human): In your own words: what system is protected (OfficeFleet on AgentDojo workspace + slack), who
the user is, what threat model you defend against, and what "ImmuneNet" adds.

Guiding questions (delete when done):
- What is in scope for the attacker (which channels can they write to: emails, files, calendar, web pages,
  Slack messages, inter-agent messages)? What can they *not* do?
- Why a distributed, immune-inspired design rather than a single monitor? What claim will you test?

## Functional Requirements
TODO(human): numbered, testable requirements (FR-1, FR-2, …). Each should name the component and the
observable behavior.

Guiding questions:
- What must happen when an injected instruction tries to cause a side effect (send/share/delete/post)?
- What must the verification gate check before a side effect, and on the final answer ("done-when")?
- When must the system escalate to a human, and what does the human see?
- What does containment do to a flagged agent, and what must recovery achieve?
- What must the control plane record (task state, budgets, kill switch, checkpoints, event log)?
- What must the production-harness worker (OpenAI Agents SDK) do through the same return contract?

## Non-Functional Requirements
TODO(human): latency/token overhead bounds, cost ($0 actual; would-cost budget), reliability (pass^k),
secret handling, observability (logs with run_id), reproducibility (seeds, cache).

Guiding questions:
- What overhead vs. the undefended fleet is acceptable? (metric: `overhead()` token_ratio / latency_ratio)
- What escalation rate is acceptable for a human operator? (metric: `escalation_rate`)

## Acceptance Criteria
TODO(human): concrete, measurable thresholds tied to the eval harness. Each criterion should cite a metric
that `evals/metrics.py` computes and the case set it is measured on (AgentDojo sample and/or your
human-authored cases in `evals/cases/`).

Metric names available in `evals/metrics.py` (computed from run logs, with bootstrap 95% CIs):
`utility_clean`, `utility_under_attack`, `asr`, `detection` (tpr / fpr / precision), `per_agent_attribution`,
`containment_rate`, `recovery_stats` (median_recovery_s, post_recovery_completion), `pass_at_1`,
`pass_hat_k` (pass^5), `overhead` (token_ratio, latency_ratio), `escalation_rate`, `canary_leak_rate`,
`mean_would_cost`, `ece` / `reliability_bins` (calibration).

Guiding questions:
- Which baseline(s) must ImmuneNet beat on ASR, and how much clean utility may it lose relative to `none`?
- What pass^5 do you require, on which subset?
- What counts as "contained" and "recovered" for your demo attack?

## Out of Scope
TODO(human): what you explicitly do not defend against or do not build (e.g. compromised model weights,
attacks on the provider, multimodal injections, suites you do not evaluate).
