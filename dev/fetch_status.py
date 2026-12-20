import asyncio
import importlib.util
import sys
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

TOKEN = open('dev/jwt_token.txt', encoding='utf-8').read().strip()


async def main():
    device_id = str(uuid.uuid4())
    async with aiohttp.ClientSession() as session:
        client = api.ZeekrApiClient(session, device_id)
        client.jwt_token = TOKEN
        print('== get_vehicle_list ==')
        vehicles = await client.get_vehicle_list()
        print(json_dumps(vehicles)[:2000])
        vin = client.extract_vin(vehicles[0])
        print('VIN:', vin)
        print('== snc auth login ==')
        await client._snc_auth_login()
        print('accessToken ok:', bool(client._new_access_token))
        print('== get_vehicle_status ==')
        data = await client.get_vehicle_status(vin)
        print(json_dumps(data)[:6000])


def json_dumps(obj):
    import json
    return json.dumps(obj, ensure_ascii=False, indent=1)


asyncio.run(main())
