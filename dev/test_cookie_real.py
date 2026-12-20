import asyncio
import hashlib
import time
import uuid

import aiohttp

BASE = 'https://api-gw-toc.zeekrlife.com'
PATH = '/zeekrlife-app-user/v1/user/pub/sms/authCode'
SECRET = 'MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCz09z6e9WOcNq+nUMX8Vq1Xe2EmJxuR3XbtureDCS90dfkok'
PHONE = '13800138000'


def gw_headers(device_id):
    timestamp = str(int(time.time() * 1000))
    nonce = str(int(time.time_ns() % 100000000))
    arr = sorted([timestamp, nonce, SECRET])
    sign = hashlib.sha1(''.join(arr).encode()).hexdigest()
    return {
        'User-Agent': f'ZeekrLife/4.0.2 (iPhone; iOS 17.4.1; Scale/3.00){device_id}',
        'request-original': 'zeekr-app',
        'Accept-Language': 'zh-Hans-CN;q=1, en-CN;q=0.9',
        'Content-Type': 'application/json',
        'x_ca_secret': SECRET,
        'Accept': '*/*',
        'riskToken': 'G4y5f5YrG1BEGxRBBEKF73higM/lOd6e',
        'Version': '2',
        'WorkspaceId': 'prod',
        'x_ca_key': 'APP-SIGN-SECRET-KEY',
        'app_type': 'IOS',
        'app_version': '4.0.2',
        'phone_model': 'iPhone13',
        'phone_version': '17.4.1',
        'x_gray_code': 'gray74',
        'x_ca_timestamp': timestamp,
        'x_ca_nonce': nonce,
        'x_ca_sign': sign,
        'app_code': 'toc_ios_zeekrapp',
        'device_id': device_id,
    }


async def main():
    async with aiohttp.ClientSession() as session:
        params = {'mobile': PHONE, 'x_ca_time': str(int(time.time() * 1000)), 'regionCode': '+86'}

        d1 = str(uuid.uuid4())
        async with session.get(BASE + PATH, params=params, headers=gw_headers(d1)) as r:
            body = await r.text()
            acw = dict(r.headers).get('Set-Cookie', '').split(';')[0]
            print('A fresh, real number  :', r.status, body[:60], '| acw_tc:', acw[:50])

        d2 = str(uuid.uuid4())
        headers2 = gw_headers(d2)
        headers2['Cookie'] = acw
        async with session.get(BASE + PATH, params=params, headers=headers2) as r:
            body = await r.text()
            print('B replay cookie, real  :', r.status, body[:60])


asyncio.run(main())
