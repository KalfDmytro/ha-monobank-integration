"""Config flow for the Monobank integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_TOKEN
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import (
    MonobankApiClient,
    MonobankApiError,
    MonobankAuthError,
    MonobankRateLimitError,
)
from .const import (
    CONF_ENABLED_ACCOUNTS,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DOMAIN,
    MIN_SCAN_INTERVAL_SECONDS,
)
from .util import account_picker_label

STEP_USER_DATA_SCHEMA = vol.Schema({vol.Required(CONF_TOKEN): str})


class MonobankConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Monobank."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> MonobankOptionsFlow:
        """Return the options flow handler for this integration."""
        return MonobankOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step: paste and validate a personal token."""
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_TOKEN]
            client = MonobankApiClient(async_get_clientsession(self.hass), token)
            try:
                info = await client.async_get_client_info()
            except MonobankAuthError:
                errors["base"] = "invalid_auth"
            except MonobankRateLimitError:
                errors["base"] = "rate_limited"
            except MonobankApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info.client_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=info.name or "Monobank",
                    data={CONF_TOKEN: token},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )


class MonobankOptionsFlow(OptionsFlow):
    """Handle options: poll interval and which Accounts to expose."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the poll interval and the Account picker."""
        errors: dict[str, str] = {}
        accounts = self.config_entry.runtime_data.data.accounts
        account_ids = [account.id for account in accounts]

        if user_input is not None:
            interval = int(user_input[CONF_SCAN_INTERVAL])
            if interval < MIN_SCAN_INTERVAL_SECONDS:
                # Enforce the rate-limit floor rather than let a user configure
                # themselves into HTTP 429s.
                errors[CONF_SCAN_INTERVAL] = "interval_too_low"
            else:
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_SCAN_INTERVAL: interval,
                        CONF_ENABLED_ACCOUNTS: user_input[CONF_ENABLED_ACCOUNTS],
                    },
                )

        options = self.config_entry.options
        current_interval = options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS
        )
        current_enabled = options.get(CONF_ENABLED_ACCOUNTS, account_ids)
        account_options = [
            SelectOptionDict(
                value=account.id,
                label=account_picker_label(
                    account.type, account.currency_code, account.masked_pans
                ),
            )
            for account in accounts
        ]

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL, default=current_interval
                ): NumberSelector(
                    NumberSelectorConfig(
                        step=1,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_ENABLED_ACCOUNTS, default=current_enabled
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=account_options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
        )
