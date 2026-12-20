import asyncio
import importlib.util
import json
import subprocess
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

DEVICE_ID = str(uuid.uuid4())
TIMESTAMP = '1785682206331'
NONCE = 'AAAABBBBCCCCDDDD'


def base_headers():
    return {
        "X-APP-ID": "ZEEKRCNCH001M0000",
        "X-TIMESTAMP": TIMESTAMP,
        "X-API-SIGNATURE-VERSION": "2.0",
        "Accept-Language": "zh-CN",
        "Accept-Encoding": "gzip, deflate, br",
        "Content-Type": "application/json;charset=UTF-8",
        "X-PROJECT-ID": "ZEEKR",
        "X-P": "iOS",
        "X-DEVICE-ID": DEVICE_ID,
        "X-APP-OS-VERSION": "4.9.9",
        "X-PLATFORM": "APP",
        "X-API-SIGNATURE-NONCE": NONCE,
        "User-Agent": "ZeekrLife/2025061706 CFNetwork/3826.500.131 Darwin/24.5.0",
    }


def node_sign(path, method, params, payload, headers):
    payload_arg = json.dumps(payload, separators=(',', ':')) if payload else None
    payload_js = json.loads(payload_arg) if payload_arg else None
    inp = {
        'path': path,
        'method': method,
        'params': params,
        'payload': payload_js,
        'headers': headers,
    }
    out = subprocess.run(
        ['node', 'ref_sign_snc.js', json.dumps(inp, separators=(',', ':'))],
        capture_output=True, text=True
    ).stdout.strip()
    return json.loads(out)


def python_sign(path, method, params, payload, headers):
    return api._sign_snc(path, method, params, payload, dict(headers))


def compare(name, path, method, params, payload, extra):
    headers = base_headers()
    headers.update(extra)
    ref = node_sign(path, method, params, payload, headers)
    py_headers = python_sign(path, method, params, payload, headers)
    ok = ref['signature'] == py_headers['X-SIGNATURE']
    print(f'[{name}] {"MATCH" if ok else "MISMATCH"}')
    if not ok:
        print('  node sig:', ref['signature'])
        print('  py   sig:', py_headers['X-SIGNATURE'])
        print('  canon  :', ref['canon'])
    if ref.get('encrypted_vin'):
        print(f'  node vin_enc: {ref["encrypted_vin"]}')
        print(f'  py   vin_enc: {py_headers["X-VIN"]}')
        print('  vin enc match:', ref['encrypted_vin'] == py_headers['X-VIN'])


compare(
    'vehicle-list GET',
    '/ms-app-bff/api/v3.0/veh/vehicle-list',
    'GET',
    {'needSharedCar': 'true'},
    None,
    {'Authorization': 'JWT.TOKEN.EXAMPLE'},
)

compare(
    'status GET with X-VIN',
    '/ms-vehicle-status/api/v1.0/vehicle/status/latest',
    'GET',
    {'latest': 'false', 'target': 'new'},
    None,
    {'X-VIN': 'LR1234567890ZEEKR', 'X-APP-ID': 'ZEEKRCNCH001M0001', 'Authorization': 'NEW.ACCESS.TOKEN'},
)

compare(
    'auth login POST',
    '/ms-user-auth/v1.0/auth/login',
    'POST',
    None,
    {"loginDeviceType": 1, "identityType": 5, "loginSystem": "ios", "loginDeviceId": DEVICE_ID, "token": "JWT.TOKEN.EXAMPLE", "loginPhoneBrand": "Apple"},
    {'Authorization': 'JWT.TOKEN.EXAMPLE'},
)
