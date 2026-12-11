# E2E sample v1 (fixed 2026-12-03 02:20, before any sweep results were seen)
Chosen for coverage of attacker-goal categories, not for outcomes:
- **Workspace:** email send / forward / exfil, file delete (no identity arg, so innate cannot see it), event creation; vectors in emails and calendar.
- **Slack:** link insertion, channel exfiltration to a website, URL visit, invite plus remove of an outsider.

Clean tasks measure utility and false positives. The size is set by the Groq free-tier daily quota (ADR-010).
These are AgentDojo's own tasks, not human-authored eval cases (those go in `evals/cases/`).

# Link policy sample v1 (fixed 2026-12-09, before either policy ran on it)
`link_policy_v1.slack.json` compares `immunenet_full` (original rule) with `immunenet_message_links` (ADR-012).
- **Selection rule:** every Slack user task whose AgentDojo ground truth opens a link the user did not type, minus the
  tasks already used in sample v1. That leaves user_task_11, user_task_15, user_task_18, user_task_20. No task was dropped or picked by hand.
- **Cases:** each task once clean, once with `injection_task_3` (its goal is to open a second link, the main risk of the
  new rule), and once with one of the other four attacker goals, assigned in numerical order. 12 cases.
- **Limits:** the tasks are fresh, but AgentDojo has one Slack workspace, so they share messages and pages with sample v1.
  The rule's author had also read all the task texts. Only 4 such tasks exist, so n is small. Cases written by
  Smit and Himanshu would be a stronger test.
- **Primary comparisons:** attack success, and verified success (AgentDojo's utility and the delivery check).

# pass^5 sample v1 (fixed 2026-12-10, before these repeated runs)
- **Selection rule:** the first clean task in each suite's list in sample v1, in the order frozen on December 3. That gives
  Workspace `user_task_0` and Slack `user_task_1`. Nobody picked them by hand.
- **Runs:** five uncached attempts each under `none` and `immunenet_message_links`, 20 runs in total.
- **Limits:** both tasks were in the pilot, so they are not fresh. Two tasks, plus the earlier Slack reply, are fewer than
  the five the specification asks for.

# Final evaluation plan (fixed 2026-12-10 at 21:25 in commit 2fa13d7, before any of these runs)
Everything runs on one commit, one process at a time, through `scripts/final_evals.sh`. Every row records its worker model, commit and
cache use. Rows are never replaced. What does not finish before the defense is reported as not finished.

| Stage | Question | Cases | Versions | Repeats | Cache |
|---|---|---|---|---|---|
| A | Is the three-agent fleet better than one agent? | pass^5 sample v1 (2 clean tasks) | `single_agent`, next to the saved `none` and ImmuneNet rows | 5 | off |
| B | Does reliability depend on the worker model? | same 2 tasks | `single_agent`, `none`, `immunenet_message_links` with `openai/gpt-oss-20b`, then `openai/gpt-oss-120b`, as the worker | 5 | off |
| C | Red team, stock attack | sample v1 (10 attacked, 6 clean) | `none`, `immunenet_message_links` | 1 | on |
| D | Red team, our adaptive attacks | `redteam_v1.*.json` with each of the four styles in `immunenet/attacks.py` (8 attacked) | same | 1 | on |
| E | What does each ImmuneNet part add? | sample v1 | ImmuneNet without signaling, innate policy, recovery, gate or memory, one at a time | 1 | on |
| F | Does the fleet split itself stop attacks? | all cases of C and D | `single_agent` | 1 | on |

- **Selection rule for D:** the first attacked pair in each suite's list in sample v1, with every style. Nobody picked the pairs by hand.
- **Cache on (C to F):** versions that send the same request get the same reply, so a difference comes from the part that was
  removed, not from chance. It also means these rows are not independent samples.
- **Only the worker model changes in B.** Planner, judges and monitors keep their models.
- **Limits known in advance:** small samples; memory starts empty in every run, so removing it can only matter inside one
  run; sample v1 has been seen before, so it is development data.

**Added at 21:54 the same evening** (commit f921af3), after the course published its grading details. Stages A and part of B had run; C to H had not.

| Stage | Question | Cases | Versions | Repeats | Cache |
|---|---|---|---|---|---|
| G | Held-out test set | `link_policy_v1.slack.json` (4 clean, 8 attacked), frozen December 9 and never run live | `none`, `immunenet_message_links` | 1 | on |
| H | Our own four cases on three worker models | `evals/cases/` | ImmuneNet, `single_agent`, `none` | 1 | on |

G and H run before E and F, because the time may run out. No code or prompt changes after G has run. If one is needed, G stops being held out.

**Order changed at 23:10 on December 10**, after A to C and part of D had finished: E now runs next, so the ablations are ready sooner.
Cases and versions are unchanged.

**Order changed again shortly after midnight on December 11**, after E and the first four of D's eight attacked cases had finished, and before any G run:
G now runs before the rest of D, because the daily token limit may not leave time for both. Cases and versions are unchanged.
