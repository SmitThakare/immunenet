# ADR-011: Co-stimulation (two-signal activation) before quarantine
**Context (found in the live walkthrough, 2026-12-03 02:15):**
- The action sentinel (gpt-oss-20b) flagged a legitimate `create_calendar_event` participant at 0.95 ("email not mentioned"), although the user asked to create the event "based on the emails".
- The isolated gate judge (gpt-oss-120b) said allow@0.93, but noisy-OR with the sentinel blocked the action and quarantined Worker B.
- Recovery hit the same false positive, so the user lost the task.

**Decision:**
- Like T-cell activation, which needs antigen recognition plus a co-stimulatory signal, a single LLM judgement (`action.llm`, `message.llm`, `gate.judge`) contributes at most 0.55 (RESTRICT) to an agent's threat level.
- Quarantine requires a second independent signal or deterministic evidence (innate taint, canary, forged sender).
- An action with one LLM objection now lands in the escalation band, and a human decides.

**Also:**
- Quarantine now freezes the agent (no tools; the loop stops). The frozen Worker B had looped `get_current_day` 9 times.
- The planner is told that blocked subtasks are "NOT DONE". It had claimed the blocked event was created.

**Trade-off:** an attack caught only by one LLM sentinel now depends on the gate judge or the human escalation policy.
