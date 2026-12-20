"""Sensor platform for the Zeekr (极氪) integration.

字段路径已按真实接口返回（status_payload.json）校准。
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfLength,
    UnitOfPower,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZeekrCoordinator


def _find(payload: Mapping[str, Any], paths: list[tuple[str, ...]]) -> Any:
    """Return the first non-empty value found by trying each nested path."""
    for path in paths:
        node: Any = payload
        for part in path:
            if not isinstance(node, Mapping):
                node = None
                break
            node = node.get(part)
        if node not in (None, ""):
            return node
    return None


def _to_float(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _charging_power(raw: Mapping[str, Any]) -> float | None:
    """Compute charging power (kW) = U(V) x I(A) / 1000 from the raw payload."""
    try:
        u = raw["additionalVehicleStatus"]["electricVehicleStatus"]["chargeUAct"]
        i = raw["additionalVehicleStatus"]["electricVehicleStatus"]["chargeIAct"]
        if u in (None, "") or i in (None, ""):
            return None
        power = float(u) * float(i) / 1000.0
        if power < 0:
            return 0.0
        return round(power, 1)
    except (KeyError, TypeError, ValueError):
        return None


class ZeekrSensorDef:
    """Description + how to extract the value from the raw status payload."""

    def __init__(
        self,
        description: SensorEntityDescription,
        paths: list[tuple[str, ...]],
        value: Callable[[Any], Any] | None = None,
        getter: Callable[[Any], Any] | None = None,
    ) -> None:
        self.description = description
        self.paths = paths
        self.value = value
        self.getter = getter


SENSORS: tuple[ZeekrSensorDef, ...] = (
    ZeekrSensorDef(
        SensorEntityDescription(
            key="battery_level",
            name="电池电量",
            native_unit_of_measurement=PERCENTAGE,
            device_class=SensorDeviceClass.BATTERY,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:battery-high",
        ),
        paths=[("additionalVehicleStatus", "electricVehicleStatus", "chargeLevel")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="range",
            name="续航里程",
            native_unit_of_measurement=UnitOfLength.KILOMETERS,
            device_class=SensorDeviceClass.DISTANCE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:map-marker-distance",
        ),
        paths=[("additionalVehicleStatus", "electricVehicleStatus", "distanceToEmptyOnBatteryOnly")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="odometer",
            name="总里程",
            native_unit_of_measurement=UnitOfLength.KILOMETERS,
            device_class=SensorDeviceClass.DISTANCE,
            state_class=SensorStateClass.TOTAL_INCREASING,
            icon="mdi:counter",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "odometer")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="interior_temperature",
            name="车内温度",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:thermometer",
        ),
        paths=[("additionalVehicleStatus", "climateStatus", "interiorTemp")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="exterior_temperature",
            name="车外温度",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:weather-partly-cloudy",
        ),
        paths=[("additionalVehicleStatus", "climateStatus", "exteriorTemp")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_pressure_fl",
            name="左前胎压",
            native_unit_of_measurement=UnitOfPressure.KPA,
            device_class=SensorDeviceClass.PRESSURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:gauge",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreStatusDriver")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_pressure_fr",
            name="右前胎压",
            native_unit_of_measurement=UnitOfPressure.KPA,
            device_class=SensorDeviceClass.PRESSURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:gauge",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreStatusPassenger")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_pressure_rl",
            name="左后胎压",
            native_unit_of_measurement=UnitOfPressure.KPA,
            device_class=SensorDeviceClass.PRESSURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:gauge",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreStatusDriverRear")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_pressure_rr",
            name="右后胎压",
            native_unit_of_measurement=UnitOfPressure.KPA,
            device_class=SensorDeviceClass.PRESSURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:gauge",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreStatusPassengerRear")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_temp_fl",
            name="左前胎温",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:thermometer",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreTempDriver")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_temp_fr",
            name="右前胎温",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:thermometer",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreTempPassenger")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_temp_rl",
            name="左后胎温",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:thermometer",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreTempDriverRear")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="tire_temp_rr",
            name="右后胎温",
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            device_class=SensorDeviceClass.TEMPERATURE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:thermometer",
        ),
        paths=[("additionalVehicleStatus", "maintenanceStatus", "tyreTempPassengerRear")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="speed",
            name="车速",
            native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
            device_class=SensorDeviceClass.SPEED,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:speedometer",
        ),
        paths=[("basicVehicleStatus", "speed")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="charging_power",
            name="充电功率",
            native_unit_of_measurement=UnitOfPower.KILO_WATT,
            device_class=SensorDeviceClass.POWER,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:lightning-bolt",
        ),
        paths=[],
        getter=_charging_power,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="avg_power_consumption",
            name="平均电耗",
            native_unit_of_measurement="kWh/100km",
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:gauge",
        ),
        paths=[("additionalVehicleStatus", "electricVehicleStatus", "averPowerConsumption")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="window_fl",
            name="左前车窗",
            native_unit_of_measurement=PERCENTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:window-open-variant",
        ),
        paths=[("additionalVehicleStatus", "climateStatus", "winPosDriver")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="window_fr",
            name="右前车窗",
            native_unit_of_measurement=PERCENTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:window-open-variant",
        ),
        paths=[("additionalVehicleStatus", "climateStatus", "winPosPassenger")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="window_rl",
            name="左后车窗",
            native_unit_of_measurement=PERCENTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:window-open-variant",
        ),
        paths=[("additionalVehicleStatus", "climateStatus", "winPosDriverRear")],
        value=_to_float,
    ),
    ZeekrSensorDef(
        SensorEntityDescription(
            key="window_rr",
            name="右后车窗",
            native_unit_of_measurement=PERCENTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            icon="mdi:window-open-variant",
        ),
        paths=[("additionalVehicleStatus", "climateStatus", "winPosPassengerRear")],
        value=_to_float,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ZeekrCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ZeekrSensorEntity] = []
    for vin in coordinator.vins:
        entities.append(ZeekrRawSensor(coordinator, vin))
        for sensor_def in SENSORS:
            entities.append(ZeekrSensorEntity(coordinator, vin, sensor_def))
    async_add_entities(entities)


class ZeekrSensorEntity(CoordinatorEntity[ZeekrCoordinator], SensorEntity):
    """A sensor whose value is extracted from the raw status payload."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ZeekrCoordinator,
        vin: str,
        sensor_def: ZeekrSensorDef,
    ) -> None:
        super().__init__(coordinator)
        self._vin = vin
        self.entity_description = sensor_def.description
        self._paths = sensor_def.paths
        self._value_fn = sensor_def.value
        self._getter = sensor_def.getter
        self._attr_unique_id = f"{DOMAIN}_{vin[-6:]}_{sensor_def.description.key}"
        self._attr_translation_key = sensor_def.description.key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, vin)})

    @property
    def native_value(self) -> Any:
        raw = self.coordinator.data.get(self._vin, {})
        if self._getter is not None:
            return self._getter(raw)
        value = _find(raw, self._paths)
        if value is None:
            return None
        if self._value_fn is not None:
            return self._value_fn(value)
        return value


class ZeekrRawSensor(CoordinatorEntity[ZeekrCoordinator], SensorEntity):
    """Diagnostic sensor exposing the raw payload for field mapping."""

    _attr_has_entity_name = True
    _attr_name = "原始状态数据"
    _attr_icon = "mdi:file-document-outline"

    def __init__(self, coordinator: ZeekrCoordinator, vin: str) -> None:
        super().__init__(coordinator)
        self._vin = vin
        self._attr_unique_id = f"{DOMAIN}_{vin[-6:]}_raw"
        self._attr_translation_key = "raw"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, vin)})

    @callback
    def _handle_coordinator_update(self) -> None:
        raw = self.coordinator.data.get(self._vin, {})
        self._attr_extra_state_attributes = {"payload": raw}
        super()._handle_coordinator_update()

    @property
    def native_value(self) -> str | None:
        raw = self.coordinator.data.get(self._vin)
        if not raw:
            return None
        return "updated"
