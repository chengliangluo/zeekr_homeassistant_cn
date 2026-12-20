// Reference: replicate the flow's gw signature with node crypto
const crypto = require('crypto');

const X_CA_SECRET = 'MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCz09z6e9WOcNq+nUMX8Vq1Xe2EmJxuR3XbtureDCS90dfkok';

function getSign(timestamp, nonce) {
    const arr = [timestamp, nonce, X_CA_SECRET];
    arr.sort();
    const combinedStr = arr.join('');
    return crypto.createHash('sha1').update(combinedStr, 'utf8').digest('hex');
}

const ts = process.argv[2] || '1785682168514';
const nonce = process.argv[3] || '12345678';
console.log(JSON.stringify({
    timestamp: ts,
    nonce: nonce,
    sign: getSign(ts, nonce),
}));
