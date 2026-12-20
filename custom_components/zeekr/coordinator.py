"""DataUpdateCoordinator for polling Zeekr vehicle status."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ZeekrApiClient, ZeekrApiError, ZeekrAuthError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class ZeekrCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Fetch vehicle status for all vehicles on an interval."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: ZeekrApiClient,
        vins: list[str],
        update_interval: timedelta,
        vehicles: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=update_interval,
        )
        self.client = client
        self.vins = vins
        self.vehicles: dict[str, dict[str, Any]] = vehicles or {}

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        data: dict[str, dict[str, Any]] = {}
        for vin in self.vins:
            try:
                data[vin] = await self.client.get_vehicle_status(vin)
            except ZeekrAuthError as err:
                # 触发 HA 的重新认证流程（reauth），而不是单纯重试
                raise ConfigEntryAuthFailed(f"Token expired / auth failed: {err}") from err
            except ZeekrApiError as err:
                _LOGGER.warning("Failed to fetch status for %s: %s", vin, err)
                continue
        if not data:
            raise UpdateFailed("No vehicle status received")
        return data
