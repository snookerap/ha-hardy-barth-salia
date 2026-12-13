"""Control select (wallbox only, opt-in): charge mode."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SaliaConfigEntry
from .const import CONF_ALLOW_CONTROL, DEVICE_WALLBOX
from .entity import SaliaEntity

MODES = ["eco", "power", "manual"]
DESCRIPTION = SelectEntityDescription(
    key="charge_mode", translation_key="charge_mode_control", options=MODES
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SaliaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    if coordinator.kind != DEVICE_WALLBOX or not entry.options.get(CONF_ALLOW_CONTROL):
        return
    async_add_entities([SaliaChargeModeSelect(coordinator)])


class SaliaChargeModeSelect(SaliaEntity, SelectEntity):
    """Charge mode. External controllers such as evcc need ``manual``."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "charge_mode")
        self._attr_unique_id = f"{coordinator.config_entry.unique_id}_charge_mode_control"
        self.entity_description = DESCRIPTION

    @property
    def current_option(self) -> str | None:
        value = self.coordinator.data.get("charge_mode")
        return value if value in MODES else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_write_verified(
            {"salia/chargemode": option}, "charge_mode", option
        )
