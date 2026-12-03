# Human escalation (course component 5)

`immunenet/escalation/`: an approval queue with pluggable channels.

## When the control plane escalates (`Trigger`)
| Trigger | Raised when |
|---|---|
| `uncertain_score` | The aggregated threat score is in the uncertain band (configured in the bus/aggregator, default [0.45, 0.70)). |
| `high_risk_action` | A side-effect call is gated as high risk (for example a new external recipient or a file share). |
| `gate` | The verification gate's judge returns "uncertain". |
| `budget_overrun` | The cost ledger raises `BudgetExceeded`. |

## API (other modules depend on these names)
```python
from immunenet.escalation import EscalationQueue, EscalationRequest, build_channel
q = EscalationQueue(build_channel("simulated"), events=event_log, timeout_s=900)
d = q.request(EscalationRequest(id, run_id, agent_id, score, "uncertain_score", summary,
                                {"function": "send_email", "args": {...}}, context={"untrusted_arg": True}))
d.approved  # bool; timeouts and expiry resolve to deny by default
q.stats()   # {"n", "approve", "deny", "timeout", "mean_latency_s"} -> escalation rate in results
```
Events emitted: `escalation.requested` and `escalation.decided`, both carrying the run_id via `EventLog`.

## Channels
| Channel | Use | Notes |
|---|---|---|
| `simulated` | Batch evals | Deterministic `SimulatedHuman` policies: `deny_if_untrusted_arg` (default: deny if `context.untrusted_arg`, `context.canary` or score ≥ 0.7), `approve_all` and `deny_all` (sensitivity bounds). |
| `cli` | Default interactive and demo fallback | Prints a sanitized summary and asks `Approve? [y/N]`. Anything but y/yes is deny. |
| `make` | Phone or email approvals | HMAC-signed payload with single-use Approve/Deny tokens, verified by polling (ADR-005). Requires `make make-provision`. |

## Safety properties (tested in `tests/test_escalation.py` and `tests/test_make.py`)
- Outbound payloads and CLI output are sanitized: canaries and key-shaped strings are removed, URL query strings stripped, markup escaped, and arguments truncated to 200 characters.
- The HMAC signature verifies, and any byte change breaks it.
- Tokens are single use, forged tokens are ignored and counted, and expiry resolves to timeout, which the queue turns into deny.
- A queue timeout means deny, so the human channel can never fail open.

## Limits (for the self-assessment)
- `SimulatedHuman` is a stand-in. A real human's error rate and latency aren't modelled, so the escalation rate is reported, while "human accuracy" is assumed.
- The Make scenarios haven't been run live (no keys tonight), and blueprints are unverified templates. See `integrations/make/README.md`.
