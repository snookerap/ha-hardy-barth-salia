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
    UnitOfFrequency,
    UnitOfTemperature,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SaliaConfigEntry
from .api import ECB1_METER_KEYS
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

_DIAG = EntityCategory.DIAGNOSTIC


def _text(key: str) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        entity_category=_DIAG,
        entity_registry_enabled_default=False,
    )


def _temp(key: str, enabled: bool = False) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=_DIAG,
        entity_registry_enabled_default=enabled,
        suggested_display_precision=1,
    )


def _energy(key: str, **kw) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        **kw,
    )


WALLBOX_SENSORS = WALLBOX_SENSORS + (
    # Charging meter: the power the car really draws (enabled), per phase (off by default).
    _power("charge_power"),
    _power("charge_power_l1", entity_registry_enabled_default=False),
    _current("charge_current_l1", entity_registry_enabled_default=False),
    _current("charge_current_l2", entity_registry_enabled_default=False),
    _current("charge_current_l3", entity_registry_enabled_default=False),
    _power("charge_power_l2", entity_registry_enabled_default=False),
    _power("charge_power_l3", entity_registry_enabled_default=False),
    SensorEntityDescription(
        key="frequency",
        translation_key="frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="power_factor",
        translation_key="power_factor",
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        entity_registry_enabled_default=False,
    ),
    _energy("energy_export", entity_registry_enabled_default=False),
    _energy("energy_total", entity_registry_enabled_default=False),
    _temp("temperature", enabled=True),
    _temp("temperature_min"),
    _temp("temperature_max"),
    SensorEntityDescription(
        key="cpu_load",
        translation_key="cpu_load",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=_DIAG,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="rcd_state",
        translation_key="rcd_state",
        entity_category=_DIAG,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="rcd_test_time",
        translation_key="rcd_test_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=_DIAG,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="phases_actual",
        translation_key="phases_actual",
        entity_category=_DIAG,
        entity_registry_enabled_default=False,
    ),
    _text("phase_switching_status"),
    _text("lm_status"),
    _text("firmware_state"),
    _text("modbus_status"),
    _text("status_text"),
    _text("auth_mode"),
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
    SensorEntityDescription(
        key="last_update",
        translation_key="last_update",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=_DIAG,
    ),
    SensorEntityDescription(
        key="device_time",
        translation_key="device_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=_DIAG,
        entity_registry_enabled_default=False,
    ),
    _current("set_current", entity_category=_DIAG, entity_registry_enabled_default=False),
    _current("scale_current", entity_category=_DIAG, entity_registry_enabled_default=False),
    SensorEntityDescription(key="pv_mode", translation_key="pv_mode", entity_category=_DIAG, entity_registry_enabled_default=False),
    SensorEntityDescription(key="ecb_type", translation_key="ecb_type", entity_category=_DIAG, entity_registry_enabled_default=False),
    SensorEntityDescription(key="load_average", translation_key="load_average", state_class=SensorStateClass.MEASUREMENT, entity_category=_DIAG, entity_registry_enabled_default=False),
    SensorEntityDescription(key="memory_free", translation_key="memory_free", state_class=SensorStateClass.MEASUREMENT, entity_category=_DIAG, entity_registry_enabled_default=False),
    SensorEntityDescription(key="disk_free", translation_key="disk_free", state_class=SensorStateClass.MEASUREMENT, entity_category=_DIAG, entity_registry_enabled_default=False),
)

# eCB1 mains meter registers from GET /api/v1/meters/0 (OBIS). Import (1.8.0) equals the
# existing "energy" sensor (jdata lgwbc), so it starts disabled to avoid a duplicate.
_OFF = {"entity_registry_enabled_default": False}


def _pf(key: str) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        entity_category=_DIAG,
        entity_registry_enabled_default=False,
    )


ECB1_SENSORS = ECB1_SENSORS + (
    _energy("energy_import_total", **_OFF),
    _energy("energy_export_total"),
    *(_energy(f"energy_import_l{n}", **_OFF) for n in (1, 2, 3)),
    *(_energy(f"energy_export_l{n}", **_OFF) for n in (1, 2, 3)),
    _power("power_import"),
    _power("power_export"),
    *(_power(f"power_import_l{n}", **_OFF) for n in (1, 2, 3)),
    *(_power(f"power_export_l{n}", **_OFF) for n in (1, 2, 3)),
    *(
        SensorEntityDescription(
            key=f"voltage_l{n}",
            translation_key=f"voltage_l{n}",
            device_class=SensorDeviceClass.VOLTAGE,
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        )
        for n in (1, 2, 3)
    ),
    *(_current(f"meter_current_l{n}", **_OFF) for n in (1, 2, 3)),
    _pf("power_factor"),
    *(_pf(f"power_factor_l{n}") for n in (1, 2, 3)),
    _text("meter_serial"),
    _text("meter_name"),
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
    def available(self) -> bool:
        # eCB1 meter registers come from a second endpoint: if only that one fails, only
        # these sensors go unavailable.
        if self._key in ECB1_METER_KEYS and self.coordinator.data is not None:
            if not self.coordinator.data.get("meter_available"):
                return False
        return super().available

    @property
    def native_value(self):
        return self.coordinator.data.get(self._key)
