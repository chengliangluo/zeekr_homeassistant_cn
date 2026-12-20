import asyncio
import importlib.util
import sys
import types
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
    numbers = ['13800000000', '13800138000', '13900000000', '13700000000']
    async with aiohttp.ClientSession() as session:
        for num in numbers:
            device_id = str(uuid.uuid4())
            client = api.ZeekrApiClient(session, device_id)
            try:
                await client.request_sms_code(num)
                print(f'{num}: OK')
            except Exception as e:
                print(f'{num}: FAIL {type(e).__name__}: {str(e)[:120]}')


asyncio.run(main())
