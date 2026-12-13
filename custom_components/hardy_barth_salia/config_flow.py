"""Config flow."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import SaliaError, async_ecb1_state, async_wallbox_device
from .const import CONF_ALLOW_CONTROL, CONF_DEVICE_TYPE, CONF_PASSWORD, CONF_USERNAME, DEVICE_ECB1, DEVICE_TYPES, DEVICE_WALLBOX, DOMAIN


class SaliaOptionsFlow(OptionsFlow):
    """Opt-in switch for the write (control) entities. Off by default."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_ALLOW_CONTROL, default=opts.get(CONF_ALLOW_CONTROL, False)
                    ): BooleanSelector(),
                    vol.Optional(
                        CONF_USERNAME, description={"suggested_value": opts.get(CONF_USERNAME)}
                    ): TextSelector(),
                    vol.Optional(
                        CONF_PASSWORD, description={"suggested_value": opts.get(CONF_PASSWORD)}
                    ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                }
            ),
        )


class SaliaConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> SaliaOptionsFlow:
        return SaliaOptionsFlow()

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
