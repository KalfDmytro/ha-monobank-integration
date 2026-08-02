# Monobank — Home Assistant integration

A Home Assistant custom integration that shows your [Monobank](https://monobank.ua/)
account balances as sensors, so you can put them on a dashboard, chart them, and
use them in automations. Read-only — it never moves money.

> **Status:** early development. This first release (slice #1) exposes a
> **Balance** sensor per account. Own funds / credit-limit sensors, a refresh
> button, an account picker, and configurable polling are tracked as follow-up
> issues.

## What you get

- One Home Assistant **device per Monobank account** (a multi-currency card
  shows up as one device per currency).
- A **Balance** sensor per account, shown in the account's own currency
  (UAH/USD/EUR…), refreshed hourly.

## Requirements

- Home Assistant 2024.8 or newer.
- A Monobank **personal API token**.

### Getting a token

1. Open **https://api.monobank.ua/** on your phone and follow the prompt to open
   the Monobank app.
2. Approve access and copy the generated token.

Keep this token private — it grants read access to your account balances.

> **Note on balances.** Monobank's balance for a *credit* card **includes** the
> credit limit. A dedicated "own funds" sensor (balance − credit limit) is
> coming in a follow-up release.

## Installation (HACS)

1. In HACS → **Custom repositories**, add
   `https://github.com/KalfDmytro/ha-monobank-integration` as an **Integration**.
2. Install **Monobank**, then restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration**, search for
   **Monobank**, and paste your token.

## Development

Tests use the Home Assistant custom-component test harness:

```bash
pip install -r requirements_test.txt
pytest
```

Design decisions live in [`docs/adr/`](docs/adr) and the product spec in
[`docs/PRD.md`](docs/PRD.md).
