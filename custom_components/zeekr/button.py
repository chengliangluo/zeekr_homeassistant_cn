"""Button platform for the Zeekr (极氪) integration.

「立即刷新」按钮：点击后向云端拉取一次最新车辆状态。
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZeekrCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ZeekrCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        ZeekrRefreshButton(coordinator, vin) for vin in coordinator.vins
    )


class ZeekrRefreshButton(CoordinatorEntity[ZeekrCoordinator], ButtonEntity):
    """Pull the latest vehicle status from the cloud when pressed."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator: ZeekrCoordinator, vin: str) -> None:
        super().__init__(coordinator)
        self._vin = vin
        self._attr_unique_id = f"{DOMAIN}_{vin[-6:]}_refresh"
        self._attr_translation_key = "refresh"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, vin)})

    async def async_press(self) -> None:
        """Trigger a refresh."""
        await self.coordinator.async_request_refresh()
