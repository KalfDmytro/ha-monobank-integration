# PRD: Monobank Home Assistant Integration (MVP)

> Glossary terms (Account, Card, Balance, Own funds, Credit limit, Token, Profile,
> Config Entry, Device, Entity) are defined in the workspace `CONTEXT.md`.
> Design decisions are recorded in `docs/adr/`.

## Problem Statement

I want to see the balances of my Monobank credit cards on my Home Assistant
dashboard, next to everything else I monitor at home, without opening the
Monobank app. Today that information lives only in the phone app, so it can't be
glanced at on a wall panel, used in automations, or tracked over time.

## Solution

A Home Assistant custom integration (installable via HACS) that connects to my
Monobank Profile with a personal Token and exposes each Account as a Device with
sensors for its Balance, Own funds, and Credit limit. Balances refresh on a slow
schedule (default hourly) to respect Monobank's rate limit, and a Refresh button
lets me pull fresh data on demand. Once installed, the account balances become
normal Home Assistant entities I can place on dashboards, chart over time, and
use in automations.

## User Stories

1. As a Home Assistant user, I want to install the Monobank integration through HACS as a custom repository, so that I can add it without manually copying files and receive updates.
2. As a Home Assistant user, I want to add the integration from the "Add Integration" UI, so that setup follows the standard Home Assistant flow I already know.
3. As a Home Assistant user, I want to paste my Monobank personal Token during setup, so that the integration can read my account data.
4. As a Home Assistant user, I want the Token to be validated with a real call during setup, so that a wrong or expired Token fails immediately with a clear message instead of creating a broken integration.
5. As a Home Assistant user, I want a helpful error if setup fails because I am rate-limited, so that I know to simply wait a minute and retry rather than assume the Token is wrong.
6. As a Home Assistant user, I want the integration to reject adding the same Profile twice, so that I don't get duplicate devices and duplicate API calls.
7. As a Home Assistant user with two Monobank Profiles, I want to add a second Token as a separate Config Entry, so that both profiles' accounts appear independently.
8. As a Home Assistant user, I want each Monobank Account to appear as its own Device, so that my accounts are cleanly separated in the device registry.
9. As a Home Assistant user, I want each Account Device to be labelled by its card type and masked card number, so that I can tell my black card from my white card at a glance.
10. As a Home Assistant user, I want a Balance sensor per Account showing the spendable amount, so that I can see the big number the Monobank app shows me.
11. As a Home Assistant user with a credit card, I want an Own funds sensor (Balance minus Credit limit), so that I can see whether the money is actually mine or borrowed, and whether I'm in the red.
12. As a Home Assistant user, I want a Credit limit sensor per Account, so that I can see how much credit is available to that account.
13. As a Home Assistant user, I want the Own funds sensor to go negative when I'm using credit, so that overdraft is visible rather than clamped to zero.
14. As a Home Assistant user, I want balances shown in the account's own currency (UAH/USD/EUR) with two decimals, so that the amounts read like money and not raw integers.
15. As a Home Assistant user with a multi-currency card, I want each currency to appear as its own Account Device, so that my UAH, USD, and EUR balances are separate and correctly denominated.
16. As a Home Assistant user, I want the balance sensors to carry the account type, cashback type, IBAN, and card number(s) as attributes, so that I can template on them without cluttering my entity list with extra sensors.
17. As a Home Assistant user, I want balances to refresh automatically on a schedule, so that the dashboard stays reasonably current on its own.
18. As a Home Assistant user, I want the default refresh interval to be conservative (hourly), so that I stay well within Monobank's limits without configuring anything.
19. As a Home Assistant user, I want to change the refresh interval in the integration's options, so that I can poll more or less often to suit me.
20. As a Home Assistant user, I want the integration to refuse an interval below the safe minimum, so that I can't accidentally configure myself into rate-limit errors.
21. As a Home Assistant user, I want a Refresh button per Profile, so that I can pull the latest balances on demand instead of waiting for the next poll.
22. As a Home Assistant user, I want the Refresh button to never cause a rate-limit error even if I press it repeatedly, so that it's always safe to use.
23. As a Home Assistant user, I want a Refresh press made right after a recent update to just show the already-current data, so that the button feels instant and doesn't fail.
24. As a Home Assistant user, I want sensors to keep their last known values when a refresh fails, so that a transient network or rate-limit hiccup doesn't blank my dashboard.
25. As a Home Assistant user, I want to be prompted to re-enter my Token if it stops working (revoked), so that I can restore the integration without deleting and re-adding it.
26. As a Home Assistant user, I want all of my accounts shown by default, so that nothing I care about is hidden by a guess about which are "credit cards".
27. As a Home Assistant user, I want an option to pick which accounts are shown, so that I can hide accounts I don't care about and keep the dashboard focused on my credit cards.
28. As a Home Assistant user, I want the account picker to label each account clearly (type, currency, masked card), so that I can choose the right ones.
29. As a Home Assistant user, I want to use the balance entities in automations (e.g. notify me when Own funds drops below a threshold), so that the data is actionable, not just visual.
30. As a Home Assistant user, I want balance history recorded, so that I can chart my balances over time.
31. As a Home Assistant user, I want to remove the integration cleanly, so that its devices and entities are fully unloaded when I no longer want it.
32. As a Home Assistant user, I want clear README instructions on obtaining a Monobank Token, so that I know exactly where to get the value I paste in.
33. As a privacy-conscious user, I want my Token and full card numbers kept out of logs and diagnostics, so that sharing diagnostics doesn't leak sensitive data.

## Implementation Decisions

- **One integration per bank, one git repo per bank** (ADR 0001, workspace level). This repo (`ha-monobank-integration`) is self-contained; no cross-bank abstraction is built speculatively.
- **HACS-compatible custom integration** under `custom_components/monobank/`, `iot_class: cloud_polling`, `config_flow: true`, targeting a recent Home Assistant (2024.x+).
- **Topology** (ADR 0001, repo level): one Config Entry per Token/Profile; one `DataUpdateCoordinator` per entry; one `/personal/client-info` call per cycle fanned out to all Accounts; one HA Device per Account (keyed by account `id`); Cards (`maskedPan`) are Device attributes/labels, not Devices.
- **Authentication:** `X-Token` request header carrying the personal Token. Base URL `https://api.monobank.ua`, endpoint `GET /personal/client-info`. This is the only endpoint used in the MVP.
- **Entities per selected Account:** three sensors — Balance (raw `balance`), Own funds (`balance − creditLimit`), Credit limit (`creditLimit`). All are `device_class: monetary`; Own funds uses `state_class: total` and may be negative. Monetary values are converted from minor units to major units (÷100) with `suggested_display_precision: 2`; unit of measurement is the account's ISO-4217 currency mapped to its alpha code (980→UAH, 840→USD, 978→EUR, …), falling back to the numeric code if unknown.
- **Descriptive fields as attributes** on the Balance sensor: `type`, `cashbackType`, `iban`, and the `maskedPan` list. Device name/model incorporates `type` and the primary masked card.
- **Stable identifiers:** entity `unique_id` = `{clientId}_{accountId}_{metric}`; Device identifier = `(monobank, accountId)`. History survives renames/reordering.
- **Config flow:** single token step → validate by calling `/client-info` once → set Config Entry `unique_id = clientId` (aborts duplicates) → title the entry with the Profile `name`. Error mapping: 401/403 → invalid auth; 429 → rate-limited/retry; network → cannot connect.
- **Reauth flow:** a 401/403 during normal updates raises the Home Assistant reauth condition, prompting the user to paste a fresh Token, updating the existing entry in place.
- **Options flow:** (a) refresh interval, default **3600s**, hard floor **60s** enforced in code; (b) account picker (multi-select) — all accounts enabled by default, each labelled by type/currency/masked card.
- **Rate-limit / refresh strategy** (ADR 0002): coordinator records the timestamp of its last successful API call; scheduled polls run at the configured interval; a manual Refresh (button-triggered) arriving within 60s of the last successful call is **coalesced** to serve cached data instead of calling the API. 429/network errors are treated as transient — last known values are retained, no flip to unavailable on a single failure.
- **Refresh control:** one `button` entity per Config Entry that requests an immediate coordinator refresh (subject to the coalescing rule above).
- **Jars deferred:** the coordinator retains the *entire* raw `/client-info` payload (accounts and jars) so that adding jar sensors later is purely additive; no jar entities are created in the MVP.
- **Diagnostics:** a redacted diagnostics dump (Token, `clientId`, full/masked PANs, and IBAN redacted).
- **Localization:** `strings.json` with English and Ukrainian translations for the config/options/reauth flows and entity names.

## Testing Decisions

- **What makes a good test here:** assert *external behavior* — the states, attributes, availability, units, and flow outcomes a user or automation observes — not internal function shapes or call counts. Tests should read like "given this Monobank response, the black-card Own funds sensor reads `-1234.56 UAH`".
- **Primary seam — the HTTP response of `/personal/client-info`.** This is the single, highest seam. Tests inject canned JSON at the aiohttp boundary (via `pytest-homeassistant-custom-component` + mocked responses) and drive the real integration end-to-end. Covered behaviors:
  - Config flow: valid token creates an entry titled with the profile name; invalid token → `invalid_auth`; 429 → rate-limit error; same `clientId` twice → aborts as duplicate; reauth updates the entry.
  - Entity creation: one Device per account; three sensors per selected account; correct `unique_id`s; descriptive fields present as attributes; hidden accounts (via options) produce no entities.
  - Value correctness: minor→major conversion and currency unit mapping; Own funds = balance − creditLimit including the negative case; multi-currency accounts denominated independently.
  - Refresh/rate-limit: a manual refresh within 60s of the last success serves cached data (no second HTTP call); a failed poll retains last known values rather than going unavailable.
- **Secondary seam — pure functions.** Minor-unit→currency conversion and own-funds math tested directly as plain functions, independent of Home Assistant, for fast and exhaustive edge-case coverage (zero credit limit, negative own funds, unknown currency code fallback).
- **Prior art:** follows the standard Home Assistant custom-integration test pattern (`pytest-homeassistant-custom-component`, `MockConfigEntry`, mocked aiohttp) used across core integrations that poll a cloud API behind a `DataUpdateCoordinator`.
- **Scope of testing for MVP:** light but focused — the config/options/reauth flows, the value math, and the rate-limit coalescing are the behaviors most likely to break and are the priority; exhaustive coverage of every attribute is not required initially.

## Out of Scope

- Any bank other than Monobank (future sibling repos).
- Any Monobank endpoint besides `/personal/client-info` (no statements/transactions history, no `/personal/statement`).
- Savings **jars** as entities (payload retained, entities deferred).
- **Webhook** / push updates (would require exposing a public HTTPS endpoint from Home Assistant); polling only for the MVP.
- Money movement of any kind — the integration is strictly read-only.
- Currency conversion / a combined "total net worth" sensor across currencies.
- A shared multi-bank abstraction layer.

## Further Notes

- Monobank rate-limits `/personal/client-info` to at most one call per 60 seconds per Token; the token may also be used by other tools, which is why the default interval is deliberately slow (hourly) and the manual button self-coalesces.
- `balance` from Monobank **includes** the credit limit for credit accounts; this is precisely why the Own funds (`balance − creditLimit`) sensor exists and why documentation should make the distinction explicit to avoid user confusion.
- Deployment target is a HACS install on a KVM-hosted Ubuntu Home Assistant, with SSH access available for manual copy during development.
