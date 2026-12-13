"""Config flow."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import SaliaError, async_ecb1_state, async_wallbox_device
from .const import CONF_DEVICE_TYPE, DEVICE_ECB1, DEVICE_TYPES, DEVICE_WALLBOX, DOMAIN


class SaliaConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            kind = user_input[CONF_DEVICE_TYPE]
            session = async_get_clientsession(self.hass)
            try:
                if kind == DEVICE_WALLBOX:
                    unique_id = (await async_wallbox_device(session, host))["serial"]
                else:
                    await async_ecb1_state(session, host)
                    unique_id = f"ecb1_{host}"
            except SaliaError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                default = "eCB1" if kind == DEVICE_ECB1 else "Salia Wallbox"
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME) or default,
                    data={CONF_HOST: host, CONF_DEVICE_TYPE: kind},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_DEVICE_TYPE, default=DEVICE_WALLBOX): SelectSelector(
                    SelectSelectorConfig(
                        options=DEVICE_TYPES,
                        translation_key=CONF_DEVICE_TYPE,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_NAME): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
