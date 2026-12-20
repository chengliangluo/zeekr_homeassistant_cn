"""Config flow for the Zeekr (极氪) integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
import uuid
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant, callback

from .api import ZeekrApiClient, ZeekrApiError, ZeekrAuthError
from .const import (
    AUTH_SMS,
    AUTH_TOKEN,
    CONF_AUTH_METHOD,
    CONF_DEVICE_ID,
    CONF_PHONE,
    CONF_SCAN_INTERVAL,
    CONF_SKIP_SEND,
    CONF_SMS_CODE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGIN_URL,
    SCAN_INTERVAL_OPTIONS,
    SMS_SEND_URL,
)

_LOGGER = logging.getLogger(__name__)


class ZeekrConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Zeekr."""

    VERSION = 1

    def __init__(self) -> None:
        self._client: ZeekrApiClient | None = None
        self._session: aiohttp.ClientSession | None = None
        self._device_id = str(uuid.uuid4())
        self._phone: str = ""
        self._token: str = ""
        self._reauth_entry: ConfigEntry | None = None

    def _get_client(self, hass: HomeAssistant) -> ZeekrApiClient:
        if self._client is None:
            # 专用 session：不信任环境代理（避免走代理出口被网关 401），
            # 且不用共享 cookie（acw_tc 一次性防重放，残留 cookie 会导致“重复提交”被拒）
            self._session = aiohttp.ClientSession(
                trust_env=False, cookie_jar=aiohttp.DummyCookieJar()
            )
            self._client = ZeekrApiClient(self._session, self._device_id)
        return self._client

    async def async_abort(
        self, *, reason: str
    ) -> ConfigFlowResult:
        if self._session is not None:
            await self._session.close()
            self._session = None
        return await super().async_abort(reason=reason)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose authentication method."""
        if user_input is not None:
            method = user_input[CONF_AUTH_METHOD]
            if method == AUTH_SMS:
                return await self.async_step_sms_phone()
            return await self.async_step_token()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_AUTH_METHOD): vol.In(
                        {AUTH_SMS: "手机号 + 短信验证码", AUTH_TOKEN: "粘贴 jwtToken（抓包获取）"}
                    )
                }
            ),
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle a reauth flow started by Home Assistant."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is not None:
            self._reauth_entry = entry
            self._device_id = entry.data.get(CONF_DEVICE_ID) or self._device_id
            self._phone = entry.data.get(CONF_PHONE, "")
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose how to re-authenticate."""
        if user_input is not None:
            method = user_input[CONF_AUTH_METHOD]
            if method == AUTH_SMS:
                return await self.async_step_sms_phone()
            return await self.async_step_token()
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_AUTH_METHOD, default=AUTH_TOKEN): vol.In(
                        {AUTH_SMS: "手机号 + 短信验证码", AUTH_TOKEN: "粘贴 jwtToken（抓包获取）"}
                    )
                }
            ),
        )

    async def async_step_sms_phone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter phone number and request a verification code."""
        errors: dict[str, str] = {}
        if user_input is not None:
            phone = user_input[CONF_PHONE]
            self._phone = phone
            skip = user_input.get(CONF_SKIP_SEND) is True
            if not skip:
                try:
                    client = self._get_client(self.hass)
                    await client.request_sms_code(phone)
                except ZeekrApiError as err:
                    errors[
                        "base"
                    ] = (
                        f"验证码发送失败：{err}。可能触发了网关风控限流，"
                        "请等待 20-30 分钟不要重试。"
                        "若你已收到过验证码，可勾选下方“我已收到验证码”直接输入。"
                    )
                    _LOGGER.exception("Failed to send SMS code")
                else:
                    return await self.async_step_sms_code()
            else:
                return await self.async_step_sms_code()
        return self.async_show_form(
            step_id="sms_phone",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PHONE): str,
                    vol.Optional(CONF_SKIP_SEND, default=False): bool,
                }
            ),
            errors=errors,
            description_placeholders={"url": LOGIN_URL},
        )

    async def async_step_sms_code(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Enter the received verification code and log in."""
        errors: dict[str, str] = {}
        if user_input is not None:
            code = user_input[CONF_SMS_CODE]
            try:
                client = self._get_client(self.hass)
                token = await client.login_with_sms(self._phone, code)
                return await self._create_entry(token)
            except ZeekrAuthError as err:
                errors["base"] = f"登录失败：{err}"
            except ZeekrApiError as err:
                errors["base"] = f"登录失败：{err}"
        return self.async_show_form(
            step_id="sms_code",
            data_schema=vol.Schema({vol.Required(CONF_SMS_CODE): str}),
            errors=errors,
        )

    async def async_step_token(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Paste a jwtToken obtained from packet capture."""
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_TOKEN]
            try:
                client = self._get_client(self.hass)
                await client.login_with_token(token)
            except ZeekrAuthError as err:
                errors["base"] = f"Token 校验失败：{err}"
            except ZeekrApiError as err:
                errors["base"] = f"Token 校验失败：{err}"
            else:
                return await self._create_entry(token.strip())
        return self.async_show_form(
            step_id="token",
            data_schema=vol.Schema({vol.Required(CONF_TOKEN): str}),
            errors=errors,
            description_placeholders={"url": LOGIN_URL},
        )

    async def _create_entry(self, token: str) -> ConfigFlowResult:
        client = self._get_client(self.hass)
        try:
            vehicles = await client.get_vehicle_list()
            vins = [vin for v in vehicles if (vin := client.extract_vin(v))]
        except ZeekrApiError as err:
            _LOGGER.exception("Failed to fetch vehicle list")
            return await self.async_abort(reason=f"获取车辆列表失败：{err}")
        if not vins:
            return await self.async_abort(reason="账号下没有可用的车辆，请确认车辆已绑定/分享到该账号")

        if self._session is not None:
            await self._session.close()
            self._session = None
        if self._reauth_entry is not None:
            entry = self._reauth_entry
            self.hass.config_entries.async_update_entry(
                entry,
                data={
                    **entry.data,
                    CONF_AUTH_METHOD: AUTH_TOKEN,
                    CONF_PHONE: self._phone or entry.data.get(CONF_PHONE, ""),
                    CONF_TOKEN: token,
                },
                options={**entry.options, "vins": vins},
            )
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
            return self.async_abort(reason="reauth_successful")
        return self.async_create_entry(
            title=f"极氪 {vins[0][-6:]}",
            data={
                CONF_AUTH_METHOD: AUTH_TOKEN,
                CONF_PHONE: self._phone or "",
                CONF_TOKEN: token,
                CONF_DEVICE_ID: self._device_id,
            },
            options={"vins": vins},
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> "ZeekrOptionsFlow":
        """Get the options flow for this handler."""
        return ZeekrOptionsFlow()


class ZeekrOptionsFlow(OptionsFlow):
    """Handle options for the Zeekr integration."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=0 if current is None else int(current)
                    ): vol.In(SCAN_INTERVAL_OPTIONS)
                }
            ),
        )
