# ADR-005: Make.com decisions are polled from a data store, with no inbound endpoint

**Status:** accepted (overnight build, 2026-12-03). **Owner:** Track D.

## Context
Human escalation (course component 5) needs a channel a person can use from a phone. Make.com can send email or Slack messages and receive link clicks through webhooks. The control plane runs on a laptop behind NAT during evals and demos, so it has no public URL.

## Decision
1. Outbound: the control plane POSTs a **sanitized, HMAC-SHA256-signed** payload to the Make webhook `immunenet-escalation-in`. The payload holds only run_id, agent_id, score, trigger, a sanitized summary, a sanitized proposed action, `token_hash`, `expires_ts` and the Approve/Deny links. It never holds raw untrusted content in bulk, canaries or keys.
2. Each request gets a fresh **single-use token** (`secrets.token_urlsafe(24)`). The token appears only inside the Approve/Deny links. Locally the control plane keeps only `sha256(token)`.
3. A click hits `immunenet-decision-in`, and Scenario B writes `{id, decision, token}` to data store `immunenet_decisions`.
4. The control plane **polls** the data store through the Make API (`GET /data-stores/{id}/data`). It accepts a record only if `sha256(token)` matches, the request hasn't expired, and the token hasn't been consumed. It then marks the token consumed. Forged records are counted (`MakeChannel.rejected`) and ignored. An expired request resolves to the queue's default, which is **deny**.

## Alternatives rejected
- **Public callback endpoint (ngrok or a cloud function):** adds an internet-facing attack surface and a moving part during the demo. Polling needs only outbound HTTPS.
- **Trust Make's decision record as-is:** anyone with data-store write access, or who learns the decision webhook URL, could approve actions. Token hashing and single use stop that.
- **Make in the blocking path for every gated action:** Make latency and outages would become availability failures. Batch evals use `SimulatedHuman`, and a timeout means deny.

## Consequences
- Decision latency is at least the poll interval (2 s by default).
- Data-store records hold tokens that have already been consumed or expired. Teardown deletes the store.
- Scenario blueprints can't be verified from public docs (no module ids), so they ship as `UNVERIFIED_TEMPLATE` and are built by hand once.
