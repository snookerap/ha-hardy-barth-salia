"""Sensors."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SaliaConfigEntry
from .const import DEVICE_WALLBOX
from .entity import SaliaEntity

_A = UnitOfElectricCurrent.AMPERE
_W = UnitOfPower.WATT


def _current(key: str, **kw) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=_A,
        state_class=SensorStateClass.MEASUREMENT,
        **kw,
    )


def _power(key: str, **kw) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=_W,
        state_class=SensorStateClass.MEASUREMENT,
        **kw,
    )


WALLBOX_SENSORS: tuple[SensorEntityDescription, ...] = (
    _current("mains_l1_current"),
    _current("mains_l2_current"),
    _current("mains_l3_current"),
    _power("mains_power"),
    _power("mains_l1_power", entity_registry_enabled_default=False),
    _power("mains_l2_power", entity_registry_enabled_default=False),
    _power("mains_l3_power", entity_registry_enabled_default=False),
    _current("internal_limit"),
    _current("external_limit"),
    _current("offered_current"),
    _current("grid_current_limit", entity_category=EntityCategory.DIAGNOSTIC),
    _current("physical_current_limit", entity_category=EntityCategory.DIAGNOSTIC),
    SensorEntityDescription(
        key="cp_state",
        translation_key="cp_state",
        device_class=SensorDeviceClass.ENUM,
        options=["A", "B", "C", "D", "E", "F"],
    ),
    SensorEntityDescription(
        key="charge_mode",
        translation_key="charge_mode",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="uptime",
        translation_key="uptime",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorEntityDescription(
        key="energy_import",
        translation_key="energy_import",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    *(
        SensorEntityDescription(
            key=f"voltage_l{n}",
            translation_key=f"voltage_l{n}",
            device_class=SensorDeviceClass.VOLTAGE,
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            state_class=SensorStateClass.MEASUREMENT,
            entity_registry_enabled_default=False,
        )
        for n in (1, 2, 3)
    ),
)

ECB1_SENSORS: tuple[SensorEntityDescription, ...] = (
    _power("power"),
    _power("power_l1"),
    _power("power_l2"),
    _power("power_l3"),
    _current("current_l1"),
    _current("current_l2"),
    _current("current_l3"),
    SensorEntityDescription(
        key="energy",
        translation_key="energy",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    _current("max_current", entity_category=EntityCategory.DIAGNOSTIC),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SaliaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    descriptions = WALLBOX_SENSORS if coordinator.kind == DEVICE_WALLBOX else ECB1_SENSORS
    async_add_entities(SaliaSensor(coordinator, d) for d in descriptions)


class SaliaSensor(SaliaEntity, SensorEntity):
    def __init__(self, coordinator, description: SensorEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.coordinator.data.get(self._key)
