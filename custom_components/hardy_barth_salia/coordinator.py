"""Data update coordinator."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    SaliaError,
    async_ecb1_state,
    async_wallbox_device,
    async_wallbox_state,
)
from .const import CONF_DEVICE_TYPE, DEVICE_WALLBOX, DOMAIN, SCAN_INTERVAL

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
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {self.host}",
            config_entry=entry,
            update_interval=SCAN_INTERVAL[self.kind],
        )
        self._session = async_get_clientsession(hass)

    async def _async_setup(self) -> None:
        if self.kind == DEVICE_WALLBOX:
            try:
                self.device = await async_wallbox_device(self._session, self.host)
            except SaliaError as err:
                raise UpdateFailed(f"Cannot read device info: {err}") from err

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            if self.kind == DEVICE_WALLBOX:
                return await async_wallbox_state(self._session, self.host)
            return await async_ecb1_state(self._session, self.host)
        except SaliaError as err:
            raise UpdateFailed(str(err)) from err
