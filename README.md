<p align="center">
  <img src="icons/icon.png" alt="Monobank integration icon" width="128" height="128">
</p>

# Monobank — Home Assistant integration

A Home Assistant custom integration that shows your [Monobank](https://monobank.ua/)
account balances as sensors, so you can put them on a dashboard, chart them, and
use them in automations. Read-only — it never moves money.

The UI (config, options, and reauth flows, plus entity names) is localized in
**English and Ukrainian**.

> **Unofficial.** This is a community project and is **not affiliated with,
> endorsed by, or supported by** monobank / Universal Bank JSC. "monobank" is a
> trademark of its respective owner; it is used here only to identify the service
> this integration works with.

## What you get

- One Home Assistant **device per Monobank account** (a multi-currency card
  shows up as one device per currency).
- Three sensors per account, each in the account's own currency (UAH/USD/EUR…):
  - **Balance** — the raw Monobank balance.
  - **Own funds** — spendable money, `balance − credit limit`. Reads **negative**
    when you are into your credit; equals Balance for a non-credit account.
  - **Credit limit** — the credit granted on the account.
- A per-profile **Refresh** button that fetches on demand. Monobank rate-limits
  `client-info` to one call per 60 s, so a press landing within 60 s of the last
  successful poll serves cached data instead of erroring — the button is always
  responsive and can never trigger a rate-limit error.
- An **options flow** to configure:
  - the **refresh interval** (default 3600 s, hard floor of 60 s), and
  - an **account picker** — hide accounts you don't care about; unticked
    accounts get no device or entities. Changes reload the integration.
- Automatic **reauth**: if you revoke the token in the Monobank app, Home
  Assistant prompts you to paste a fresh one and updates the entry in place —
  no delete-and-re-add.
- A redacted **diagnostics** download (token, client id, card numbers, and IBANs
  are stripped) so you can share it safely when reporting issues.

## Requirements

- Home Assistant **2024.12** or newer.
- A Monobank **personal API token**.

### Getting a token

1. Open **https://api.monobank.ua/** on your phone and follow the prompt to open
   the Monobank app.
2. Approve access and copy the generated token.

Keep this token private — it grants read access to your account balances.

## Installation (HACS)

1. In HACS → **Custom repositories**, add
   `https://github.com/KalfDmytro/ha-monobank-integration` as an **Integration**.
2. Install **Monobank**, then restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration**, search for
   **Monobank**, and paste your token.

After setup, use the entry's **Configure** button to change the refresh interval
or hide accounts.

## Balance vs. own funds

Monobank reports a credit card's `balance` **with the credit limit included**.
So a card with a ₴20 000 limit and ₴3 000 of your own money reports a balance of
₴23 000 — the ₴20 000 you can borrow plus your ₴3 000. That number overstates
what is actually yours.

The **Own funds** sensor exists to fix this: it is `balance − credit limit`, i.e.
the ₴3 000 that is genuinely yours, and it goes **negative** once you spend into
the credit line. For a debit account (no credit limit) Own funds simply equals
Balance. Use **Own funds** in automations that should react to your real money
(e.g. "notify me when own funds drop below ₴500").

## Development

Home Assistant's test harness runs on Linux (it imports the Unix-only `fcntl`
module), so run the suite on Linux or in WSL/CI:

```bash
pip install -r requirements_test.txt
pytest
```

CI runs the same suite on Python 3.13.

Design decisions live in [`docs/adr/`](docs/adr) and the product spec in
[`docs/PRD.md`](docs/PRD.md).
