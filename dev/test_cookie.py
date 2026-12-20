import asyncio
import time
import uuid

import aiohttp

BASE = 'https://api-gw-toc.zeekrlife.com'
PATH = '/zeekrlife-app-user/v1/user/pub/sms/authCode'
SECRET = 'MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCz09z6e9WOcNq+nUMX8Vq1Xe2EmJxuR3XbtureDCS90dfkok'


def gw_headers(device_id):
    timestamp = str(int(time.time() * 1000))
    nonce = str(int(time.time_ns() % 100000000))
    arr = sorted([timestamp, nonce, SECRET])
    sign = __import__('hashlib').sha1(''.join(arr).encode()).hexdigest()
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


async def call(session, device_id, extra_cookie=None):
    params = {'mobile': '13800000000', 'x_ca_time': str(int(time.time() * 1000)), 'regionCode': '+86'}
    headers = gw_headers(device_id)
    if extra_cookie:
        headers['Cookie'] = extra_cookie
    async with session.get(BASE + PATH, params=params, headers=headers) as resp:
        body = await resp.text()
        return resp.status, body[:80], dict(resp.headers).get('Set-Cookie', '')


async def main():
    device_id = str(uuid.uuid4())
    async with aiohttp.ClientSession() as session:
        # 1) fresh session, first request (capture acw_tc)
        s1, b1, c1 = await call(session, device_id)
        print('1 fresh session        :', s1, b1)
        print('   set-cookie:', c1[:100])

        # 2) same session (aiohttp auto-sends the acw_tc cookie from step1)
        s2, b2, _ = await call(session, device_id)
        print('2 same session(cookie) :', s2, b2)

        # 3) fresh session but manually send the captured acw_tc
        acw = c1.split(';')[0] if c1 else ''
        if acw:
            async with aiohttp.ClientSession() as s3:
                st3, b3, _ = await call(s3, str(uuid.uuid4()), extra_cookie=acw)
                print('3 fresh ses + acw_tc   :', st3, b3)
        else:
            print('3 no acw_tc captured')


asyncio.run(main())
