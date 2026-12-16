"""Shared entity base."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEVICE_WALLBOX, DOMAIN
from .coordinator import SaliaCoordinator


class SaliaEntity(CoordinatorEntity[SaliaCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: SaliaCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        if coordinator.kind == DEVICE_WALLBOX:
            dev = coordinator.device
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, entry.unique_id)},
                name=entry.title,
                manufacturer="Hardy Barth (eCharge)",
                model=dev.get("modelname"),
                sw_version=dev.get("software_version"),
                serial_number=dev.get("serial"),
                configuration_url=f"http://{coordinator.host}/",
            )
        else:
            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, entry.unique_id)},
                name=entry.title,
                manufacturer="Hardy Barth (eCharge)",
                model="eCB1",
                serial_number=(coordinator.data or {}).get("meter_serial"),
                configuration_url=f"http://{coordinator.host}/",
            )

    @property
    def available(self) -> bool:
        # A missing field shows as "unknown" (state None), not "unavailable".
        return super().available
