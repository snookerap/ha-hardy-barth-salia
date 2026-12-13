"""Control switch (wallbox only, opt-in): pause charging."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SaliaConfigEntry
from .const import CONF_ALLOW_CONTROL, DEVICE_WALLBOX
from .entity import SaliaEntity

DESCRIPTION = SwitchEntityDescription(key="pause_charging", translation_key="pause_charging_control")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SaliaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    if coordinator.kind != DEVICE_WALLBOX or not entry.options.get(CONF_ALLOW_CONTROL):
        return
    async_add_entities([SaliaPauseSwitch(coordinator)])


class SaliaPauseSwitch(SaliaEntity, SwitchEntity):
    """On = no current is offered to the car (it stays plugged in)."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "pause_charging")
        self._attr_unique_id = f"{coordinator.config_entry.unique_id}_pause_control"
        self.entity_description = DESCRIPTION

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get("pause_charging")

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_write_verified(
            {"salia/pausecharging": "1"}, "pause_charging", True
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_write_verified(
            {"salia/pausecharging": "0"}, "pause_charging", False
        )
