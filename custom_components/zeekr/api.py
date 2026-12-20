"""API client for the domestic Chinese Zeekr (极氪) app backend.

实现链路（来自 aourwz 的 Node-RED 流，7X 等新款车型）：
1. 手机号+验证码 通过老网关 api-gw-toc 登录 -> jwtToken
2. 在新网关 snc-tsp-api 上：
   - GET /ms-app-bff/api/v3.0/veh/vehicle-list   (Authorization: jwtToken)
   - POST /ms-user-auth/v1.0/auth/login          -> newAccessToken/refreshToken
   - GET /ms-vehicle-status/api/v1.0/vehicle/status/latest  (X-VIN AES加密, Authorization: newAccessToken)
所有 snc 请求带 HMAC-SHA256 签名（X-SIGNATURE）。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import time
from typing import Any
from urllib.parse import urlencode

import aiohttp
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .const import (
    GW_APP_CODE,
    GW_BASE,
    GW_RISK_TOKEN,
    GW_USER_AGENT,
    GW_X_CA_KEY,
    GW_X_CA_SECRET,
    LOGIN_URL,
    NEW_AUTH_LOGIN_URL,
    NEW_AUTH_REFRESH_URL,
    SMS_SEND_URL,
    SNC_APP_SECRET,
    SNC_BASE,
    SNC_USER_AGENT,
    SNC_X_APP_ID_BASE,
    SNC_X_APP_ID_STATUS,
    VEHICLE_LIST_URL,
    VEHICLE_STATUS_URL,
    VIN_AES_IV,
    VIN_AES_KEY,
)

_LOGGER = logging.getLogger(__name__)

# 需要参与 snc 签名计算的请求头（小写）
_SIGNED_HEADERS = (
    "x-app-id",
    "content-type",
    "x-api-signature-nonce",
    "x-timestamp",
    "x-api-signature-version",
    "x-project-id",
    "authorization",
    "accept-language",
    "x-vin",
    "x-device-id",
    "x-platform",
)

_OK_CODE = "000000"


class ZeekrApiError(Exception):
    """Raised when the Zeekr API returns an error."""


class ZeekrAuthError(ZeekrApiError):
    """Raised on authentication failures."""


def _encrypt_vin(vin: str) -> str:
    """AES-128-CBC encrypt the VIN for the X-VIN header (PKCS7)."""
    key = VIN_AES_KEY.encode()
    iv = VIN_AES_IV.encode()
    padder = padding.PKCS7(128).padder()
    data = padder.update(vin.encode()) + padder.finalize()
    encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ciphertext = encryptor.update(data) + encryptor.finalize()
    return base64.b64encode(ciphertext).decode()


def _sign_snc(
    path: str,
    method: str,
    params: dict[str, Any] | None,
    payload: dict[str, Any] | None,
    headers: dict[str, str],
) -> dict[str, str]:
    """Compute the X-SIGNATURE HMAC-SHA256 and return the final headers."""
    headers = dict(headers)

    if headers.get("X-VIN"):
        headers["X-VIN"] = _encrypt_vin(headers["X-VIN"])

    signed_keys = sorted(
        (k for k in headers if k.lower() in _SIGNED_HEADERS),
        key=lambda k: k.lower(),
    )
    header_part = ""
    content_type = ""
    for key in signed_keys:
        lowered = key.lower()
        if lowered == "content-type":
            content_type = headers[key]
        value = headers[key]
        if lowered in ("x-vin", "authorization") and not value:
            continue
        header_part += f"{lowered}:{value}\n"

    query_part = ""
    if params:
        parts = []
        for key in sorted(params.keys()):
            value = str(params[key])
            escaped = value.replace("*", "%2A").replace("%2F", "/").replace("%3F", "?")
            parts.append(f"{key}={escaped}")
        query_part = "&".join(parts) + "\n"

    body_md5_part = ""
    if payload is not None and "application/json" in content_type:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        body_md5_part = base64.b64encode(hashlib.md5(body.encode()).digest()).decode() + "\n"

    canonical = (
        header_part
        + query_part
        + body_md5_part
        + method.upper()
        + "\n"
        + path
    )
    signature = hmac.new(
        SNC_APP_SECRET.encode(), canonical.encode(), hashlib.sha256
    ).digest()
    headers["X-SIGNATURE"] = base64.b64encode(signature).decode()
    return headers


class ZeekrApiClient:
    """Client for the Zeekr domestic backend."""

    def __init__(self, session: aiohttp.ClientSession, device_id: str) -> None:
        self._session = session
        self.device_id = device_id
        self.jwt_token: str | None = None
        self._new_access_token: str | None = None
        self._new_refresh_token: str | None = None

    @property
    def session(self) -> aiohttp.ClientSession:
        """The underlying aiohttp session (for lifecycle management)."""
        return self._session

    # ---------------- 老网关（api-gw-toc）：登录 ----------------

    def _gw_headers(self) -> dict[str, str]:
        timestamp = str(int(time.time() * 1000))
        nonce = str(int(time.time_ns() % 100000000))
        arr = sorted([timestamp, nonce, GW_X_CA_SECRET])
        sign = hashlib.sha1("".join(arr).encode()).hexdigest()
        return {
            "User-Agent": f"{GW_USER_AGENT}{self.device_id}",
            "request-original": "zeekr-app",
            "Accept-Language": "zh-Hans-CN;q=1, en-CN;q=0.9",
            "Content-Type": "application/json",
            "x_ca_secret": GW_X_CA_SECRET,
            "Accept": "*/*",
            "riskToken": GW_RISK_TOKEN,
            "Version": "2",
            "WorkspaceId": "prod",
            "x_ca_key": GW_X_CA_KEY,
            "app_type": "IOS",
            "app_version": "4.0.2",
            "phone_model": "iPhone13",
            "phone_version": "17.4.1",
            "x_gray_code": "gray74",
            "x_ca_timestamp": timestamp,
            "x_ca_nonce": nonce,
            "x_ca_sign": sign,
            "app_code": GW_APP_CODE,
            "device_id": self.device_id,
        }

    async def request_sms_code(self, phone: str) -> None:
        """Request an SMS verification code (老网关)."""
        # regionCode 传 "+86"，由 aiohttp 编码为 %2B86（与真实 APP 一致；
        # 若直接传 "%2B86" 会被二次编码成 %252B86，真实号码可能触发网关校验失败）
        await self._gw_get(
            SMS_SEND_URL,
            params={
                "mobile": phone,
                "x_ca_time": str(int(time.time() * 1000)),
                "regionCode": "+86",
            },
        )

    async def login_with_sms(self, phone: str, code: str) -> str:
        """Login with phone + SMS code, return jwtToken."""
        payload = {
            "mobile": phone,
            "deviceId": self.device_id,
            "smsCode": code,
            "channel": 2,
            "x_ca_time": str(int(time.time() * 1000)),
            "deviceName": "iPhone13",
            "skipSmsCode": "0",
            "regionCode": "+86",
            "ip": "192.168.1.1",
        }
        data = await self._gw_post(LOGIN_URL, payload)
        token = self._extract_token(data)
        self.jwt_token = token
        return token

    async def login_with_token(self, token: str) -> None:
        """Store a captured jwtToken and validate it via the vehicle list."""
        self.jwt_token = token.strip()
        try:
            await self.get_vehicle_list()
        except ZeekrApiError:
            self.jwt_token = None
            raise

    @staticmethod
    def _extract_token(data: Any) -> str:
        if isinstance(data, dict):
            for key in ("jwtToken", "token", "accessToken"):
                if data.get(key):
                    return str(data[key])
        raise ZeekrAuthError("登录成功但未返回 token")

    # ---------------- 新网关（snc-tsp-api）：车辆数据 ----------------

    def _snc_headers(
        self,
        path: str,
        method: str,
        params: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
        extra: dict[str, str] | None = None,
    ) -> dict[str, str]:
        nonce = hashlib.md5(
            f"{time.time_ns()}{self.device_id}".encode()
        ).hexdigest().upper()
        headers = {
            "X-APP-ID": SNC_X_APP_ID_BASE,
            "X-TIMESTAMP": str(int(time.time() * 1000)),
            "X-API-SIGNATURE-VERSION": "2.0",
            "Accept-Language": "zh-CN",
            "Accept-Encoding": "gzip, deflate, br",
            "Content-Type": "application/json;charset=UTF-8",
            "X-PROJECT-ID": "ZEEKR",
            "X-P": "iOS",
            "X-DEVICE-ID": self.device_id,
            "X-APP-OS-VERSION": "4.9.9",
            "X-PLATFORM": "APP",
            "X-API-SIGNATURE-NONCE": nonce,
            "User-Agent": SNC_USER_AGENT,
        }
        if extra:
            headers.update(extra)
        return _sign_snc(path, method, params, payload, headers)

    async def _gw_get(
        self, path: str, params: dict[str, Any] | None = None
    ) -> Any:
        return await self._request("GET", GW_BASE + path, params=params, gw=True)

    async def _gw_post(self, path: str, payload: dict[str, Any]) -> Any:
        return await self._request(
            "POST", GW_BASE + path, payload=payload, gw=True
        )

    async def _snc_request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
        extra: dict[str, str] | None = None,
    ) -> Any:
        headers = self._snc_headers(path, method, params, payload, extra)
        url = SNC_BASE + path
        if params:
            url += "?" + urlencode(params)
        return await self._request(method, url, payload=payload, headers=headers)

    async def _request(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        gw: bool = False,
    ) -> Any:
        if headers is None:
            headers = {}
        # 签名基于紧凑 JSON 计算，请求体必须发送完全相同的字节
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        try:
            async with self._session.request(
                method,
                url,
                params=params if gw else None,
                data=body,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                text = await resp.text()
                if resp.status < 200 or resp.status >= 300:
                    raise ZeekrApiError(
                        f"请求失败: HTTP {resp.status} {resp.reason} body={text[:300]}"
                    )
                data = json.loads(text) if text else {}
        except aiohttp.ClientError as err:
            raise ZeekrApiError(f"请求失败: {err}") from err
        return self._unwrap(data)

    @staticmethod
    def _unwrap(data: dict[str, Any]) -> Any:
        if not isinstance(data, dict):
            raise ZeekrApiError(f"响应格式异常: {data!r}")
        code = str(data.get("code", ""))
        if code != _OK_CODE:
            msg = data.get("msg") or data.get("message") or code
            if code in ("1000", "1001", "2000", "2001", "2002"):
                raise ZeekrAuthError(f"登录已失效: {msg}")
            raise ZeekrApiError(f"接口错误: {msg} ({code})")
        return data.get("data")

    # ---------------- 业务方法 ----------------

    async def get_vehicle_list(self) -> list[dict[str, Any]]:
        """Return vehicles via the new gateway (needs jwtToken)."""
        data = await self._snc_request(
            "GET",
            VEHICLE_LIST_URL,
            params={"needSharedCar": "true"},
            extra={"Authorization": self.jwt_token or ""},
        )
        if isinstance(data, list):
            return data
        raise ZeekrApiError(f"车辆列表响应异常: {data!r}")

    async def _snc_auth_login(self) -> None:
        payload = {
            "loginDeviceType": 1,
            "identityType": 5,
            "loginSystem": "ios",
            "loginDeviceId": self.device_id,
            "token": self.jwt_token or "",
            "loginPhoneBrand": "Apple",
        }
        data = await self._snc_request(
            "POST",
            NEW_AUTH_LOGIN_URL,
            payload=payload,
            extra={"Authorization": self.jwt_token or ""},
        )
        if not isinstance(data, dict):
            raise ZeekrApiError(f"登录响应异常: {data!r}")
        self._new_access_token = data.get("accessToken")
        self._new_refresh_token = data.get("refreshToken")
        if not self._new_access_token:
            raise ZeekrAuthError("新版登录未返回 accessToken")

    async def _snc_refresh_token(self) -> None:
        if not (self._new_access_token and self._new_refresh_token):
            raise ZeekrAuthError("缺少 refreshToken，无法刷新")
        payload = {
            "loginDeviceType": 1,
            "loginDeviceId": self.device_id,
            "loginPhoneBrand": "Apple",
            "loginSystem": "ios",
            "refreshToken": self._new_refresh_token,
            "accessToken": self._new_access_token,
        }
        data = await self._snc_request(
            "POST",
            NEW_AUTH_REFRESH_URL,
            payload=payload,
            extra={"Authorization": self.jwt_token or ""},
        )
        if isinstance(data, dict):
            self._new_access_token = data.get("accessToken") or self._new_access_token
            self._new_refresh_token = data.get("refreshToken") or self._new_refresh_token

    async def get_vehicle_status(self, vin: str) -> dict[str, Any]:
        """Return the status payload for a vehicle (新网关)."""
        if not self._new_access_token:
            await self._snc_auth_login()
        try:
            return await self._fetch_status(vin)
        except ZeekrAuthError:
            try:
                await self._snc_refresh_token()
            except ZeekrAuthError:
                await self._snc_auth_login()
            return await self._fetch_status(vin)

    async def _fetch_status(self, vin: str) -> dict[str, Any]:
        data = await self._snc_request(
            "GET",
            VEHICLE_STATUS_URL,
            params={"latest": "false", "target": "new"},
            extra={
                "X-VIN": vin,
                "X-APP-ID": SNC_X_APP_ID_STATUS,
                "Authorization": self._new_access_token or "",
            },
        )
        if isinstance(data, list):
            return {"vehicles": data}
        return dict(data or {})

    @staticmethod
    def extract_vin(vehicle: dict[str, Any]) -> str | None:
        """Extract the VIN from a vehicle dict regardless of key casing."""
        if not isinstance(vehicle, dict):
            return None
        for key in ("vin", "vehicleVin", "vehicleId", "vehicle_id"):
            value = vehicle.get(key)
            if value:
                return str(value)
        return None
