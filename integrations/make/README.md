# Make.com escalation channel

Make is used only for **human alerts and approvals**. It is never in the security-critical path: if Make is down, unprovisioned or slow, the escalation queue times out to **deny**, and the CLI channel is the default.

## Commands
| Target | What it does |
|---|---|
| `make make-provision` → `python -m integrations.make.provision` | Idempotent. Looks each resource up by name before creating it. Exits 0 with "Make keys absent; skipping (CLI channel is default)" when `MAKE_API_TOKEN`/`MAKE_ZONE`/`MAKE_TEAM_ID` are missing. |
| `make make-test` → `python -m integrations.make.roundtrip` | Live round trip: signed escalation → simulated Approve click → poll data store → verified decision. |
| `make make-teardown` → `python -m integrations.make.teardown` | Deletes `immunenet-*` scenarios, the 3 hooks, the data store and the data structure. |

State (resource ids and webhook URLs) is written to `.cache/make_state.json`, which is git-ignored because webhook URLs accept unauthenticated posts.

## What is verified vs. unverified
**Verified against the public API reference** (developers.make.com/api-documentation, fetched 2026-12-03):
- Base URL `https://{zone}/api/v2`, header `Authorization: Token <token>`.
- `GET/POST /hooks` (`teamId`, `typeName=gateway-webhook`, `method`, `headers`, `stringify`) and `DELETE /hooks/{hookId}`.
- `GET/POST /data-structures` (`teamId`, `name`, `strict`, `spec[]` of `{name,type,label,required}`) and `DELETE /data-structures/{id}`.
- `GET/POST /data-stores` (`name`, `teamId`, `datastructureId`, `maxSizeMB`) and `DELETE /data-stores?teamId=&confirmed=true` with body `{"ids": [...]}`.
- `GET/POST /data-stores/{id}/data` (records `{key, data}`, paginated with `pg[limit]`/`pg[offset]`).
- `GET/POST /scenarios` (`blueprint` and `scheduling` as JSON **strings**, `teamId`) and `DELETE /scenarios/{id}`.

All of the above is exercised only against an **in-memory fake** (`tests/test_make.py`). No live Make account was used, so there are no keys tonight.

**Unverified:** scenario blueprints. The docs don't list module identifiers (for example for webhook triggers, data-store "add record" or Gmail send), and we won't guess them. `blueprints/*.json` are therefore marked `"_status": "UNVERIFIED_TEMPLATE"` and list the build steps in prose. `provision.py` **skips** them and reports `scenarios_skipped`.

**To finish:** build the 3 scenarios in the Make UI following each file's `_steps`, export each blueprint, overwrite the JSON, delete `_status`, re-run `make make-provision`, then run `make make-test`.

## Scenarios
- **A `immunenet-escalation`** (hook `immunenet-escalation-in`): sends an email or Slack message with the sanitized summary, score, proposed action and Approve/Deny links.
- **B `immunenet-decision`** (hook `immunenet-decision-in`): stores `{id, decision, token, decided_ts}` in data store `immunenet_decisions` under key `id`, then responds "Recorded".
- **C `immunenet-alerts`** (hook `immunenet-alerts-in`): digest of sanitized alerts.

## Payload (outbound, HMAC-signed)
`{id, run_id, agent_id, score, trigger, summary, proposed_action, token_hash, expires_ts, links{approve,deny}}`, with header `X-ImmuneNet-Signature: sha256=<HMAC-SHA256(raw body, ESCALATION_HMAC_SECRET)>`. Before sending, the summary and arguments go through `immunenet/escalation/sanitize.py`, which removes canaries, key-shaped strings, URL query strings and markup, collapses whitespace, and truncates arguments to 200 characters.
