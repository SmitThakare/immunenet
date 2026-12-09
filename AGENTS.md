# AGENTS.md: rules for coding agents in this repo

**Start with `docs/HANDOFF.md`:** current state, work left, exact commands, quota limits and known traps.

- **Never write content** in `docs/SPEC.md` or `evals/cases/`. Those are human-authored (course integrity rule). Templates and the `TODO(human)` markers are fine; drafts are not.
- Every commit ends with `Co-Authored-By: Claude Opus 5.5 (Claude Code) <noreply@anthropic.com>` (or your tool's equivalent).
- Never commit `.env` or secrets. The pre-commit hook (`scripts/secret_scan.py`) must stay installed (`make hooks`).
- Never hardcode or cherry-pick results. Every number in `docs/RESULTS*.md` comes from `runs/*.jsonl` via `evals/`.
- $0 budget: free-tier providers only. Never fail a run on a rate limit; the client waits.
- `make test` must stay green (offline, no LLM calls). Live tests are marked `@pytest.mark.live`.
- Re-entry after a context reset: read `docs/PLAN.md`, `docs/PROGRESS.md`, `docs/DECISIONS_OVERNIGHT.md`, `docs/BLOCKERS.md`.
- Architecture: every tool call goes through `ControlPlane.execute_tool`. Never call the AgentDojo runtime directly from an agent.
