# Rate-limit and refresh strategy

`/personal/client-info` is hard-limited to **one call per 60 seconds per token** (HTTP 429 on excess), and the token may be shared with other tools. We therefore poll **infrequently** via a single `DataUpdateCoordinator` — default **1 hour**, adjustable through an options flow, with a **60-second hard floor** enforced in code — and treat rate-limit/network errors as transient (keep last known values, retry next cycle) rather than flipping sensors to unavailable.

To keep data feeling fresh without polling often, we add **one "Refresh" button per config entry** that requests an immediate coordinator refresh. The coordinator records the timestamp of its last successful API call; a refresh landing **within 60 s** of it is **coalesced** — it serves the already-current cached data instead of firing a request that would 429. Thus the button is always responsive and can never cause a rate-limit error.

## Consequences

- Balances can be up to one poll interval stale; the button is the fresh-on-demand path.
- Webhook-based push updates are explicitly deferred (they'd require exposing a public HTTPS endpoint from Home Assistant).
