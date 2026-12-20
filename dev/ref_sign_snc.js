const crypto = require('crypto');

const TO_BE_SIGNED_HEADER = [
  "x-app-id","content-type","x-api-signature-nonce","x-timestamp",
  "x-api-signature-version","x-project-id","authorization",
  "accept-language","x-vin","x-device-id","x-platform",
];
const VIN_KEY = 'a01a6db985a2f5d4';
const VIN_IV = 'ed446b8b8845013d';
const APP_SECRET = '890efe3207af95348b95f66b2ee7da04';

function encryptVin(vin) {
  const cipher = crypto.createCipheriv('aes-128-cbc', VIN_KEY, VIN_IV);
  let enc = cipher.update(vin, 'utf8', 'base64');
  enc += cipher.final('base64');
  return enc;
}

function sign(path, method, params, payload, headers) {
  const req = { headers: Object.assign({}, headers), params: params || null, payload: payload || null };
  const keys = Object.keys(req.headers)
    .filter(k => TO_BE_SIGNED_HEADER.includes(k.toLowerCase()))
    .sort((a, b) => a.toLowerCase().localeCompare(b.toLowerCase()));
  let headerPart = '';
  let contentType = '';
  for (const key of keys) {
    if (key.toLowerCase() === 'x-vin' && req.headers[key]) {
      req.headers[key] = encryptVin(req.headers[key]);
    }
    if (key.toLowerCase() === 'content-type') contentType = req.headers[key];
    let value = Array.isArray(req.headers[key]) ? req.headers[key].join(',') : req.headers[key];
    if ((key.toLowerCase() === 'x-vin' || key.toLowerCase() === 'authorization') && (!value || value.length === 0)) continue;
    headerPart += `${key.toLowerCase()}:${value}\n`;
  }
  let queryPart = '';
  if (req.params) {
    const parts = [];
    for (const k of Object.keys(req.params).sort()) {
      let v = String(req.params[k]).replace(/\*/g, '%2A').replace(/%2F/gi, '/').replace(/%3F/gi, '?');
      parts.push(`${k}=${v}`);
    }
    queryPart = parts.join('&') + '\n';
  }
  let bodyMd5Part = '';
  if (req.payload && contentType.includes('application/json')) {
    bodyMd5Part = crypto.createHash('md5').update(JSON.stringify(req.payload)).digest('base64') + '\n';
  }
  const canon = headerPart + queryPart + bodyMd5Part + method.toUpperCase() + '\n' + path;
  const sig = crypto.createHmac('sha256', APP_SECRET).update(canon).digest('base64');
  return JSON.stringify({ signature: sig, canon, encrypted_vin: req.headers['X-VIN'] || null });
}

const inputs = JSON.parse(process.argv[2]);
const out = sign(inputs.path, inputs.method, inputs.params, inputs.payload, inputs.headers);
console.log(out);
