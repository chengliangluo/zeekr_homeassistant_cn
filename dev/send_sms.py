import asyncio
import hashlib
import sys
import time
import uuid

import aiohttp

BASE = 'https://api-gw-toc.zeekrlife.com'
SMS_URL = '/zeekrlife-app-user/v1/user/pub/sms/authCode'
SECRET = 'MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCz09z6e9WOcNq+nUMX8Vq1Xe2EmJxuR3XbtureDCS90dfkok'
RISK_TOKEN = 'G4y5f5YrG1BEGxRBBEKF73higM/lOd6e'
USER_AGENT = 'ZeekrLife/4.0.2 (iPhone; iOS 17.4.1; Scale/3.00)'


def gw_headers(device_id):
    timestamp = str(int(time.time() * 1000))
    nonce = str(int(time.time_ns() % 100000000))
    arr = sorted([timestamp, nonce, SECRET])
    sign = hashlib.sha1(''.join(arr).encode()).hexdigest()
    return {
        'User-Agent': f'{USER_AGENT}{device_id}',
        'request-original': 'zeekr-app',
        'Accept-Language': 'zh-Hans-CN;q=1, en-CN;q=0.9',
        'Content-Type': 'application/json',
        'x_ca_secret': SECRET,
        'Accept': '*/*',
        'riskToken': RISK_TOKEN,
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
    phone = sys.argv[1]
    device_id = str(uuid.uuid4())
    params = {
        'mobile': phone,
        'x_ca_time': str(int(time.time() * 1000)),
        'regionCode': '+86',
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(
            BASE + SMS_URL, params=params, headers=gw_headers(device_id)
        ) as resp:
            body = await resp.text()
            print('HTTP:', resp.status)
            print('body:', body)


asyncio.run(main())
