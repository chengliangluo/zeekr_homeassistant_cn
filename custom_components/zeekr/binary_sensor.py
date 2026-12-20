"""Binary sensor platform for the Zeekr (极氪) integration.

字段路径为最佳猜测，拿到原始返回后按实际字段调整。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZeekrCoordinator


def _as_bool(value: Any) -> bool | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        low = value.lower()
        if low in ("true", "1", "yes", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
    return None


def _find(payload: Mapping[str, Any], paths: list[tuple[str, ...]]) -> Any:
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


def _engine_running(raw: Mapping[str, Any]) -> bool | None:
    """Engine/power is on when engineStatus is not off."""
    try:
        status = raw["basicVehicleStatus"]["engineStatus"]
    except (KeyError, TypeError):
        return None
    if status in (None, ""):
        return None
    return status.lower() not in ("engine-off", "off", "0", "false")


def _tire_warning(raw: Mapping[str, Any]) -> bool | None:
    """Any tyre pressure/temperature warning flag set."""
    try:
        maint = raw["additionalVehicleStatus"]["maintenanceStatus"]
    except (KeyError, TypeError):
        return None
    keys = (
        "tyrePreWarningDriver",
        "tyrePreWarningPassenger",
        "tyrePreWarningDriverRear",
        "tyrePreWarningPassengerRear",
        "tyreTempWarningDriver",
        "tyreTempWarningPassenger",
        "tyreTempWarningDriverRear",
        "tyreTempWarningPassengerRear",
    )
    values = [maint.get(k) for k in keys]
    if not any(v not in (None, "") for v in values):
        return None
    return any(_as_bool(v) for v in values)


def _lock_unlocked(raw: Mapping[str, Any]) -> bool | None:
    """车锁状态。LOCK 设备类的语义是 on = 已解锁，off = 已上锁。

    实测（轮询对照手机 App 操作）：centralLockingStatus '1' = 已上锁，'0' = 已解锁。
    """
    value = _find(
        raw,
        [("additionalVehicleStatus", "drivingSafetyStatus", "centralLockingStatus")],
    )
    if value in (None, ""):
        return None
    if str(value) == "1":
        return False
    if str(value) == "0":
        return True
    return None


class ZeekrBinarySensorDef:
    def __init__(
        self,
        description: BinarySensorEntityDescription,
        paths: list[tuple[str, ...]],
        getter: Any | None = None,
    ) -> None:
        self.description = description
        self.paths = paths
        self.getter = getter


BINARY_SENSORS: tuple[ZeekrBinarySensorDef, ...] = (
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="door_locked",
            name="车锁",
            device_class=BinarySensorDeviceClass.LOCK,
            icon="mdi:car-door-lock",
        ),
        paths=[],
        getter=_lock_unlocked,
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="charging",
            name="充电中",
            device_class=BinarySensorDeviceClass.POWER,
            icon="mdi:ev-station",
        ),
        paths=[("additionalVehicleStatus", "electricVehicleStatus", "isCharging")],
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="plugged_in",
            name="充电枪已连接",
            device_class=BinarySensorDeviceClass.PLUG,
            icon="mdi:power-plug",
        ),
        paths=[("additionalVehicleStatus", "electricVehicleStatus", "isPluggedIn")],
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="engine_running",
            name="车辆电源开启",
            device_class=BinarySensorDeviceClass.POWER,
            icon="mdi:power",
        ),
        paths=[],
        getter=_engine_running,
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="tire_warning",
            name="胎压报警",
            device_class=BinarySensorDeviceClass.PROBLEM,
            icon="mdi:car-tire-alert",
        ),
        paths=[],
        getter=_tire_warning,
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="door_driver_open",
            name="左前门",
            device_class=BinarySensorDeviceClass.DOOR,
            icon="mdi:car-door",
        ),
        paths=[
            ("additionalVehicleStatus", "drivingSafetyStatus", "doorOpenStatusDriver")
        ],
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="door_passenger_open",
            name="右前门",
            device_class=BinarySensorDeviceClass.DOOR,
            icon="mdi:car-door",
        ),
        paths=[
            ("additionalVehicleStatus", "drivingSafetyStatus", "doorOpenStatusPassenger")
        ],
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="door_driver_rear_open",
            name="左后门",
            device_class=BinarySensorDeviceClass.DOOR,
            icon="mdi:car-door",
        ),
        paths=[
            (
                "additionalVehicleStatus",
                "drivingSafetyStatus",
                "doorOpenStatusDriverRear",
            )
        ],
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="door_passenger_rear_open",
            name="右后门",
            device_class=BinarySensorDeviceClass.DOOR,
            icon="mdi:car-door",
        ),
        paths=[
            (
                "additionalVehicleStatus",
                "drivingSafetyStatus",
                "doorOpenStatusPassengerRear",
            )
        ],
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="trunk_open",
            name="后备箱",
            device_class=BinarySensorDeviceClass.OPENING,
            icon="mdi:car-back",
        ),
        paths=[("additionalVehicleStatus", "drivingSafetyStatus", "trunkOpenStatus")],
    ),
    ZeekrBinarySensorDef(
        BinarySensorEntityDescription(
            key="hood_open",
            name="前机盖",
            device_class=BinarySensorDeviceClass.OPENING,
            icon="mdi:car-select",
        ),
        paths=[
            ("additionalVehicleStatus", "drivingSafetyStatus", "engineHoodOpenStatus")
        ],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ZeekrCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ZeekrBinarySensorEntity] = []
    for vin in coordinator.vins:
        for sensor_def in BINARY_SENSORS:
            entities.append(ZeekrBinarySensorEntity(coordinator, vin, sensor_def))
    async_add_entities(entities)


class ZeekrBinarySensorEntity(
    CoordinatorEntity[ZeekrCoordinator], BinarySensorEntity
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ZeekrCoordinator,
        vin: str,
        sensor_def: ZeekrBinarySensorDef,
    ) -> None:
        super().__init__(coordinator)
        self._vin = vin
        self.entity_description = sensor_def.description
        self._paths = sensor_def.paths
        self._getter = sensor_def.getter
        self._attr_unique_id = f"{DOMAIN}_{vin[-6:]}_{sensor_def.description.key}"
        self._attr_translation_key = sensor_def.description.key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, vin)})

    @property
    def is_on(self) -> bool | None:
        raw = self.coordinator.data.get(self._vin, {})
        if self._getter is not None:
            return self._getter(raw)
        return _as_bool(_find(raw, self._paths))
