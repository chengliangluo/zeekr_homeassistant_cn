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


async def trace_req(label, method, url, params=None, data=None, headers=None):
    print(f'\n##### {label} #####')

    def on_request_start(session, ctx, params_):
        print('REQ method:', params_.method)
        print('REQ url:', params_.url)
        print('REQ headers:')
        for k, v in params_.headers.items():
            print(f'   {k}: {v}')
        print('REQ data/body:', params_.data)

    trace = aiohttp.TraceConfig()
    trace.on_request_start.append(on_request_start)
    async with aiohttp.ClientSession(trace_configs=[trace]) as session:
        async with session.request(method, url, params=params, data=data, headers=headers) as resp:
            body = await resp.text()
            print('RESP:', resp.status, body[:60])


async def main():
    FAKE = '13800000000'
    ts = str(int(time.time() * 1000))
    ns = str(int(time.time_ns() % 100000000))
    devid = str(uuid.uuid4())

    # ---- plugin path ----
    client = api.ZeekrApiClient(aiohttp.ClientSession(), devid)
    plugin_headers = client._gw_headers()
    plugin_params = {
        'mobile': FAKE,
        'x_ca_time': str(int(time.time() * 1000)),
        'regionCode': '+86',
    }

    # ---- inline path ----
    arr = sorted([ts, ns, const.GW_X_CA_SECRET])
    sign = hashlib.sha1(''.join(arr).encode()).hexdigest()
    inline_headers = {
        'User-Agent': f'{const.GW_USER_AGENT}{devid}',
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
        'x_ca_timestamp': ts,
        'x_ca_nonce': ns,
        'x_ca_sign': sign,
        'app_code': const.GW_APP_CODE,
        'device_id': devid,
    }

    # diff
    if plugin_headers == inline_headers:
        print('headers: IDENTICAL')
    else:
        print('headers: DIFFERENT')
        for k in sorted(set(plugin_headers) | set(inline_headers)):
            p = plugin_headers.get(k, '<MISSING>')
            i = inline_headers.get(k, '<MISSING>')
            if p != i:
                print(f'  {k}: plugin={p!r} inline={i!r}')

    # plugin request via _request
    try:
        await client.request_sms_code(FAKE)
        print('plugin request_sms_code: OK')
    except Exception as e:
        print('plugin request_sms_code: FAIL', str(e)[:120])

    # inline request
    url = const.GW_BASE + const.SMS_SEND_URL
    await trace_req('inline', 'GET', url, params=plugin_params, headers=inline_headers)


asyncio.run(main())
