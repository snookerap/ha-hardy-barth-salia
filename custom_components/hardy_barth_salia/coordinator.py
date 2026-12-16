"""Data update coordinator."""
from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    SaliaError,
    async_ecb1_state,
    async_wallbox_device,
    async_wallbox_state,
    async_wallbox_write,
)
from .const import (
    CONF_DEVICE_TYPE,
    CONF_PASSWORD,
    CONF_USERNAME,
    CONTROL_VERIFY_DELAY,
    DEVICE_WALLBOX,
    DOMAIN,
    SCAN_INTERVAL,
)

if TYPE_CHECKING:
    from . import SaliaConfigEntry

_LOGGER = logging.getLogger(__name__)


class SaliaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll one wallbox or one eCB1."""

    config_entry: SaliaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SaliaConfigEntry) -> None:
        self.kind: str = entry.data[CONF_DEVICE_TYPE]
        self.host: str = entry.data["host"]
        self.device: dict[str, Any] = {}
        self._meter_failed = False
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {self.host}",
            config_entry=entry,
            update_interval=SCAN_INTERVAL[self.kind],
        )
        self._session = async_get_clientsession(hass)
        user = entry.options.get(CONF_USERNAME)
        self._auth = (
            aiohttp.BasicAuth(user, entry.options.get(CONF_PASSWORD, "")) if user else None
        )

    async def _async_setup(self) -> None:
        if self.kind == DEVICE_WALLBOX:
            try:
                self.device = await async_wallbox_device(self._session, self.host, self._auth)
            except SaliaError as err:
                raise UpdateFailed(f"Cannot read device info: {err}") from err

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            if self.kind == DEVICE_WALLBOX:
                return await async_wallbox_state(self._session, self.host, self._auth)
            data = await async_ecb1_state(self._session, self.host, self._auth)
        except SaliaError as err:
            raise UpdateFailed(str(err)) from err
        # Log the optional meter endpoint once when it fails and once when it recovers.
        if not data.get("meter_available") and not self._meter_failed:
            _LOGGER.warning(
                "%s: /api/v1/meters/0 not readable (%s); meter sensors unavailable",
                self.host,
                data.get("meter_error"),
            )
            self._meter_failed = True
        elif data.get("meter_available") and self._meter_failed:
            _LOGGER.info("%s: /api/v1/meters/0 readable again", self.host)
            self._meter_failed = False
        return data

    async def async_write_verified(
        self, payload: dict[str, str], key: str, expected: Any
    ) -> None:
        """Write to the wallbox, then read back and fail loudly if it did not take effect."""
        try:
            await async_wallbox_write(
                self._session,
                self.host,
                payload,
                self._auth,
                firmware=self.device.get("software_version"),
            )
        except SaliaError as err:
            raise HomeAssistantError(f"Write to {self.host} failed: {err}") from err
        await asyncio.sleep(CONTROL_VERIFY_DELAY)
        await self.async_refresh()
        if self.data.get(key) != expected:
            raise HomeAssistantError(
                f"{self.host} accepted the request but {key} is "
                f"{self.data.get(key)!r}, expected {expected!r} (firmware may ignore this topic)"
            )
