# Config-entry / device / entity topology

One Monobank `X-Token` returns every account for a profile in a single `/personal/client-info` call, so we map **one config entry per token (profile)** — not per account — and fan the single response out to all accounts. Each **account** becomes one Home Assistant **device** (keyed by account `id`), because balance/creditLimit/type/iban all live at the account level and `maskedPan` is an array of cards under it; making each card a device would duplicate the balance and orphan the account-level fields. This rejects the user's initial "each card is a device / each account is an entry" framing in favour of the API's own identity model, and keeps us to exactly one rate-limited API call per poll.

## Consequences

- A multi-currency card surfaces as several accounts, hence several devices (one per currency).
- Two Monobank profiles = two config entries, each with its own token and coordinator.
- Card numbers (`maskedPan`) are device attributes/labels, not devices.
