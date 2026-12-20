import asyncio
import importlib.util
import sys
import types
import time
import uuid
from enum import Enum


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

import aiohttp


async def main():
    device_id = str(uuid.uuid4())
    async with aiohttp.ClientSession() as session:
        client = api.ZeekrApiClient(session, device_id)
        headers = client._gw_headers()
        params = {
            'mobile': '13800138000',
            'x_ca_time': str(int(time.time() * 1000)),
            'regionCode': '+86',
        }
        url = const.GW_BASE + const.SMS_SEND_URL
        async with session.get(url, params=params, headers=headers) as resp:
            print('status:', resp.status)
            body = await resp.text()
            print('resp-headers:')
            for k, v in resp.headers.items():
                print(f'  {k}: {v}')
            print('body:', body)


asyncio.run(main())
