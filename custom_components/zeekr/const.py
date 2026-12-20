"""Constants for the Zeekr (极氪) integration."""

from datetime import timedelta
from homeassistant.const import CONF_TOKEN, Platform

DOMAIN = "zeekr"

# CONF_PHONE 已在较新的 Home Assistant 中从 homeassistant.const 移除，
# 因此在组件内部自行定义，保持配置项键名稳定。
CONF_PHONE = "phone"
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]

CONF_AUTH_METHOD = "auth_method"
AUTH_SMS = "sms"
AUTH_TOKEN = "token"
CONF_SMS_CODE = "sms_code"
CONF_DEVICE_ID = "device_id"
CONF_SKIP_SEND = "skip_send"

# 轮询间隔：默认关闭后台自动轮询，改为「打开页面/点按钮/调服务」时按需刷新
DEFAULT_SCAN_INTERVAL: int | None = None
MIN_SCAN_INTERVAL = timedelta(minutes=1)
CONF_SCAN_INTERVAL = "scan_interval"
# 选项流里可选的后台刷新间隔（分钟，0 = 关闭）
SCAN_INTERVAL_OPTIONS = {
    0: "关闭（仅手动刷新）",
    5: "5 分钟",
    10: "10 分钟",
    30: "30 分钟",
    60: "60 分钟",
}

MANUFACTURER = "Zeekr (极氪)"

# ================= 极氪国内 APP 接口 =================
# 登录网关（老网关，用于手机号/验证码登录）
GW_BASE = "https://api-gw-toc.zeekrlife.com"
# 新款车辆数据网关（7X 等新款走这里，带 HMAC-SHA256 签名）
SNC_BASE = "https://snc-tsp-api.zeekrlife.com"

# 登录
SMS_SEND_URL = "/zeekrlife-app-user/v1/user/pub/sms/authCode"
LOGIN_URL = "/zeekrlife-app-user/v1/user/pub/login/mobile"
# 新版
VEHICLE_LIST_URL = "/ms-app-bff/api/v3.0/veh/vehicle-list"
NEW_AUTH_LOGIN_URL = "/ms-user-auth/v1.0/auth/login"
NEW_AUTH_REFRESH_URL = "/ms-user-auth/v1.0/auth/refreshToken"
VEHICLE_STATUS_URL = "/ms-vehicle-status/api/v1.0/vehicle/status/latest"

# ================= 签名 / 加密密钥（来自 Node-RED 流） =================
GW_X_CA_SECRET = (
    "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCz09z6e9WOcNq+nUMX8Vq1Xe2Em"
    "JxuR3XbtureDCS90dfkok"
)
GW_RISK_TOKEN = "G4y5f5YrG1BEGxRBBEKF73higM/lOd6e"
GW_X_CA_KEY = "APP-SIGN-SECRET-KEY"
GW_APP_CODE = "toc_ios_zeekrapp"

SNC_APP_SECRET = "890efe3207af95348b95f66b2ee7da04"
VIN_AES_KEY = "a01a6db985a2f5d4"
VIN_AES_IV = "ed446b8b8845013d"
SNC_X_APP_ID_STATUS = "ZEEKRCNCH001M0001"
SNC_X_APP_ID_BASE = "ZEEKRCNCH001M0000"

SNC_USER_AGENT = "ZeekrLife/2025061706 CFNetwork/3826.500.131 Darwin/24.5.0"
GW_USER_AGENT = "ZeekrLife/4.0.2 (iPhone; iOS 17.4.1; Scale/3.00)"
