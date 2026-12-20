"""The Zeekr (极氪) integration."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .api import ZeekrApiClient, ZeekrApiError, ZeekrAuthError
from .const import (
    CONF_DEVICE_ID,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MANUFACTURER,
    PLATFORMS,
)
from .coordinator import ZeekrCoordinator

_LOGGER = logging.getLogger(__name__)

# 内部车型代码 -> 显示名称（暂无完整映射时兜底用）
_MODEL_NAMES = {
    "CX1E": "Zeekr 7X",
}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration (no YAML configuration)."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Zeekr from a config entry."""
    # 专用 session：不信任环境代理（避免走代理出口被网关 401），
    # 且不用共享 cookie（acw_tc 一次性防重放，残留 cookie 会导致“重复提交”被拒）
    session = aiohttp.ClientSession(
        trust_env=False, cookie_jar=aiohttp.DummyCookieJar()
    )
    device_id = entry.data.get(CONF_DEVICE_ID) or ""
    client = ZeekrApiClient(session, device_id)
    client.jwt_token = entry.data.get(CONF_TOKEN)

    vins: list[str] = list(entry.options.get("vins", []))
    vehicles: dict[str, dict[str, Any]] = {}
    try:
        vehicle_list = await client.get_vehicle_list()
        for v in vehicle_list:
            if vin := client.extract_vin(v):
                vehicles[vin] = v
    except ZeekrAuthError as err:
        # Token 失效：交给 HA 弹出重新认证流程
        raise ConfigEntryAuthFailed(f"Token 已失效，请重新登录：{err}") from err
    except ZeekrApiError as err:
        if not vins:
            raise ConfigEntryNotReady(f"无法获取车辆列表：{err}") from err
        _LOGGER.warning("无法获取车辆列表，使用已保存的 VIN：%s", err)
    if not vins:
        vins = list(vehicles)

    interval = DEFAULT_SCAN_INTERVAL
    if raw := entry.options.get(CONF_SCAN_INTERVAL):
        try:
            interval = timedelta(minutes=float(raw))
        except (TypeError, ValueError):
            pass

    coordinator = ZeekrCoordinator(hass, client, vins, interval, vehicles)
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator
    _register_devices(hass, entry, vehicles)

    async def _async_refresh_service(call: ConfigType) -> None:
        """Service: zeekr.refresh — pull fresh status for all vehicles."""
        for coord in hass.data[DOMAIN].values():
            if isinstance(coord, ZeekrCoordinator):
                await coord.async_request_refresh()

    hass.services.async_register(DOMAIN, "refresh", _async_refresh_service)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _register_devices(
    hass: HomeAssistant, entry: ConfigEntry, vehicles: dict[str, dict[str, Any]]
) -> None:
    """Register one Home Assistant device per vehicle."""
    dev_reg = dr.async_get(hass)
    for vin, info in vehicles.items():
        dev_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, vin)},
            name=info.get("nickName") or f"极氪 {vin[-6:]}",
            manufacturer=MANUFACTURER,
            model=_MODEL_NAMES.get(info.get("appModelCode"), "Zeekr"),
            sw_version=info.get("displayOSVersion") or None,
        )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        if hass.services.has_service(DOMAIN, "refresh"):
            hass.services.async_remove(DOMAIN, "refresh")
        coordinator = hass.data[DOMAIN].pop(entry.entry_id, None)
        if coordinator is not None and coordinator.client.session is not None:
            await coordinator.client.session.close()
    return unload_ok
