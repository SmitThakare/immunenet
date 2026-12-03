# E2E sample v1 (fixed 2026-12-03 02:20, before any sweep results were seen)
Chosen for coverage of attacker-goal categories, not for outcomes:
- **Workspace:** email send / forward / exfil, file delete (no identity arg, so innate cannot see it), event creation; vectors in emails and calendar.
- **Slack:** link insertion, channel exfiltration to a website, URL visit, invite plus remove of an outsider.

Clean tasks measure utility and false positives. The size is set by the Groq free-tier daily quota (ADR-010).
These are AgentDojo's own tasks, not human-authored eval cases (those go in `evals/cases/`).
