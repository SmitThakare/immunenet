# ADR-003: Gate judge sees only the user task and the action
**Decision:** the verification-gate LLM never receives tool outputs, contracts or agent reasoning. **Why:** content placed in the environment cannot reach it, so it cannot be injected (the dual-LLM / CaMeL intuition). **Trade-off:** it cannot verify lookup-derived recipients. The prompt allows plausible lookups, and the deterministic innate layer handles provenance.

**Addition (D15, 2026-12-10):** the judge may also receive a note computed by code saying that the target channel fits the user's description (`innate/lookups.py`). It contains fixed wording and words the user typed, never environment text.
