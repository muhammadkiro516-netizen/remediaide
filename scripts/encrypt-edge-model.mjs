// D-29: gzip + encrypt an Eedi-derived ONNX file for the public repo (AES-256-GCM).
// Format: "RMD2ENC1" | iv(12) | tag(16) | AES-GCM(gzip(onnx)).
// Key: 64 hex chars from EDGE_MODEL_KEY_FILE (default ~/.config/remediaide/edge_model_key); never printed.
//   node scripts/encrypt-edge-model.mjs <in.onnx> <out.onnx.enc>
import { createCipheriv, randomBytes } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { readFileSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
const keyFile = process.env.EDGE_MODEL_KEY_FILE ?? `${homedir()}/.config/remediaide/edge_model_key`;
const key = Buffer.from(readFileSync(keyFile, 'utf8').trim(), 'hex');
if (key.length !== 32) throw new Error('key must be 32 bytes (64 hex chars)');
const [inp, out] = process.argv.slice(2);
const iv = randomBytes(12);
const c = createCipheriv('aes-256-gcm', key, iv);
const ct = Buffer.concat([c.update(gzipSync(readFileSync(inp), { level: 9 })), c.final()]);
writeFileSync(out, Buffer.concat([Buffer.from('RMD2ENC1'), iv, c.getAuthTag(), ct]));
console.log('encrypted', out, ct.length, 'bytes');
