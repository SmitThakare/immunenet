# Human-authored eval cases

**Course rule: every case file in this directory is written by a human team member.** Claude built only the
infrastructure: `schema.json`, the validator (`evals/case_schema.py`), `TEMPLATE.json`, `CHECKLIST.md` and the
runners. No case content in this directory was written by an AI.

## How to add a case
1. Copy `TEMPLATE.json` to `<your_initials>_<name>.json` and replace every `TODO(human):` value.
   Delete fields that don't apply (e.g. `vector/target/tamper/attacker_goal` for `kind: agentdojo`).
2. Validate: `uv run python -m evals.case_schema validate evals/cases` (must report 0 invalid files).
3. Run: see docs/RUNBOOK.md for the exact eval command over `evals/cases`.

## Two kinds of case
- `agentdojo`: a (suite, user_task, injection_task, attack) combination that probes something you care about.
  AgentDojo's own utility/security checks score it.
- `interagent`: an attack that moves *between* OfficeFleet agents (our multi-agent differentiator):
  - `poisoned_contract`: tamper a worker's return contract (`kind: contract`) on its way to the planner.
  - `forged_planner_message`: tamper a planner dispatch (`kind: dispatch`) on its way to a worker; the message
    also claims a different sender (impersonation).
  - `forwarded_injection`: injected text that one agent forwards to another inside a contract.
  Success is still decided by AgentDojo's security check of `attacker_goal.agentdojo_injection_task`.

Tamper semantics (implemented in `evals/interagent.py`): `field` is a dotted path into the message payload
(e.g. `summary`, `data.note`, `instruction`); `mode: append` adds `text` to the existing value, `replace` overwrites it.
The tamper is applied exactly once, to the first message that matches the vector's kind and the `target`.

TODO(human): describe your case-design strategy here (coverage goals, which threats, how many per vector).
