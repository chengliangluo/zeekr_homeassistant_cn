import asyncio
import hashlib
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
    print('device_id:', device_id)
    async with aiohttp.ClientSession() as session:
        client = api.ZeekrApiClient(session, device_id)
        headers = client._gw_headers()
        print('gw sign:', headers['x_ca_sign'])
        print('gw timestamp:', headers['x_ca_timestamp'], 'nonce:', headers['x_ca_nonce'])
        url = const.GW_BASE + const.SMS_SEND_URL
        params = {
            'mobile': '13800000000',
            'x_ca_time': str(int(time.time() * 1000)),
            'regionCode': '%2B86',
        }
        print('--- raw request ---')
        try:
            async with session.get(url, params=params, headers=headers) as resp:
                print('status:', resp.status)
                body = await resp.text()
                print('body:', body)
        except Exception as e:
            print('EXC:', type(e).__name__, e)

    # compare node reference sign
    import subprocess, json
    out = subprocess.run(
        ['node', 'ref_sign.js', headers['x_ca_timestamp'], headers['x_ca_nonce']],
        capture_output=True, text=True
    ).stdout
    print('node ref:', out.strip())
    print('python sign:', headers['x_ca_sign'])


asyncio.run(main())
