"""Config flow for the Monobank integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    MonobankApiClient,
    MonobankApiError,
    MonobankAuthError,
    MonobankRateLimitError,
)
from .const import DOMAIN

STEP_USER_DATA_SCHEMA = vol.Schema({vol.Required(CONF_TOKEN): str})


class MonobankConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Monobank."""

    VERSION = 1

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
