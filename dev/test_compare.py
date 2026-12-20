import asyncio
import hashlib
import importlib.util
import sys
import time
import types
import uuid
from enum import Enum

import aiohttp


class _Platform(Enum):
    SENSOR = 'sensor'
    BINARY_SENSOR = 'binary_sensor'


ha = types.ModuleType('homeassistant')
ha_const = types.ModuleType('homeassistant.const')
ha_const.CONF_PHONE = 'phone'
ha_const.CONF_TOKEN = 'token'
ha_const.Platform = _Platform
sys.modules['homeassistant'] = ha
sys.modules['homeassistant.const'] = ha_const

folder = 'custom_components/zeekr'
pkg = types.ModuleType('zeekr')
pkg.__path__ = [folder]
sys.modules['zeekr'] = pkg

for name in ('const', 'api'):
    spec = importlib.util.spec_from_file_location(f'zeekr.{name}', folder + f'/{name}.py')
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f'zeekr.{name}'] = mod
    spec.loader.exec_module(mod)
const = sys.modules['zeekr.const']
api = sys.modules['zeekr.api']


async def main():
    REAL = '13800138000'
    FAKE = '13800000000'

    async with aiohttp.ClientSession() as session:
        print('=== 插件的方法 (client.request_sms_code) ===')
        for label, num in [('真实号', REAL), ('假号', FAKE)]:
            client = api.ZeekrApiClient(session, str(uuid.uuid4()))
            try:
                await client.request_sms_code(num)
                print(f'  {label}: OK 000000')
            except Exception as e:
                print(f'  {label}: FAIL {str(e)[:90]}')
            await asyncio.sleep(2)

        print('=== 独立脚本方法 (inline headers) ===')
        for label, num in [('真实号', REAL), ('假号', FAKE)]:
            headers = inline_gw_headers(str(uuid.uuid4()))
            params = {'mobile': num, 'x_ca_time': str(int(time.time() * 1000)), 'regionCode': '+86'}
            url = const.GW_BASE + const.SMS_SEND_URL
            async with session.get(url, params=params, headers=headers) as resp:
                body = await resp.text()
                print(f'  {label}: HTTP {resp.status} {body[:50]}')
            await asyncio.sleep(2)


def inline_gw_headers(device_id):
    timestamp = str(int(time.time() * 1000))
    nonce = str(int(time.time_ns() % 100000000))
    arr = sorted([timestamp, nonce, const.GW_X_CA_SECRET])
    sign = hashlib.sha1(''.join(arr).encode()).hexdigest()
    return {
        'User-Agent': f'{const.GW_USER_AGENT}{device_id}',
        'request-original': 'zeekr-app',
        'Accept-Language': 'zh-Hans-CN;q=1, en-CN;q=0.9',
        'Content-Type': 'application/json',
        'x_ca_secret': const.GW_X_CA_SECRET,
        'Accept': '*/*',
        'riskToken': const.GW_RISK_TOKEN,
        'Version': '2',
        'WorkspaceId': 'prod',
        'x_ca_key': const.GW_X_CA_KEY,
        'app_type': 'IOS',
        'app_version': '4.0.2',
        'phone_model': 'iPhone13',
        'phone_version': '17.4.1',
        'x_gray_code': 'gray74',
        'x_ca_timestamp': timestamp,
        'x_ca_nonce': nonce,
        'x_ca_sign': sign,
        'app_code': const.GW_APP_CODE,
        'device_id': device_id,
    }


asyncio.run(main())
