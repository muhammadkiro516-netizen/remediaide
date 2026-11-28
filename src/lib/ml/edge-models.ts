/**
 * RemediAide 2.0 — load the edge models (D-29). Server-only.
 * - L2 bilingual TF-IDF (MAP + MAP-ID, MIT): committed file models-edge/l2_tfidf_bi_v1.json.gz.
 * - L1 CO-KT ONNX + browser LightGBM ONNX: Eedi-derived weights (CC BY-NC-ND) are never in the public repo. Sources, in
 *   order: EDGE_MODEL_DIR (local dev, plain files) → a local models-edge/<file>.enc (git-ignored) → the PRIVATE Vercel
 *   Blob store (EDGE_MODEL_BLOB_URL, read with BLOB_READ_WRITE_TOKEN); .enc files are gzip + AES-256-GCM and decrypted
 *   with EDGE_MODEL_KEY (Vercel env only) → a PRIVATE Hugging Face model repo (HF_MODEL_REPO + HF_MODEL_TOKEN).
 *   Bytes are cached in memory and /tmp; keys/tokens never leave the server.
 */
import { createDecipheriv } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { gunzipSync } from 'node:zlib';
import { onnxRunner } from './cokt';
import type { EdgeModels } from './edge';
import { TfidfL2 } from './l2_tfidf';

export const L1_FILE = 'cokt5_fp32.onnx'; // D-29d: int8 failed the argmax criterion in onnxruntime-web
const EDGE_DIR = () => path.join(process.cwd(), 'models-edge');

export function edgeConfigured(env: NodeJS.ProcessEnv = process.env): boolean {
  if (env.ML_EDGE === 'off') return false;
  return Boolean(env.EDGE_MODEL_DIR || (env.EDGE_MODEL_KEY && (env.EDGE_MODEL_BLOB_URL || existsSync(path.join(EDGE_DIR(), `${L1_FILE}.enc`))))
                 || (env.HF_MODEL_REPO && env.HF_MODEL_TOKEN));
}

const MAGIC = Buffer.from('RMD2ENC1');

/** "RMD2ENC1" | iv(12) | tag(16) | AES-256-GCM(gzip(onnx)) (scripts/encrypt-edge-model.mjs). Throws on a wrong key. */
export function decryptModel(blob: Buffer, keyHex: string): Uint8Array {
  if (!blob.subarray(0, 8).equals(MAGIC)) throw new Error('not an encrypted edge model');
  const key = Buffer.from(keyHex.trim(), 'hex');
  if (key.length !== 32) throw new Error('EDGE_MODEL_KEY must be 64 hex characters');
  const d = createDecipheriv('aes-256-gcm', key, blob.subarray(8, 20));
  d.setAuthTag(blob.subarray(20, 36));
  return new Uint8Array(gunzipSync(Buffer.concat([d.update(blob.subarray(36)), d.final()])));
}

/** Private model file bytes (L1 CO-KT ONNX or the browser LightGBM ONNX). Never logs the token. */
export async function privateModelBytes(file: string, env: NodeJS.ProcessEnv = process.env,
                                        fetchImpl: typeof fetch = fetch): Promise<Uint8Array> {
  if (!/^[\w.-]+\.(onnx|json)$/.test(file)) throw new Error('invalid model file name');
  if (env.EDGE_MODEL_DIR) return new Uint8Array(readFileSync(path.join(env.EDGE_MODEL_DIR, file)));
  const enc = path.join(EDGE_DIR(), `${file}.enc`);
  if (env.EDGE_MODEL_KEY && existsSync(enc)) return decryptModel(readFileSync(enc), env.EDGE_MODEL_KEY);
  const tmp = path.join('/tmp', `rmd2-${file}`);
  if (existsSync(tmp)) return new Uint8Array(readFileSync(tmp));
  if (env.EDGE_MODEL_KEY && env.EDGE_MODEL_BLOB_URL && env.BLOB_READ_WRITE_TOKEN) {
    const res = await fetchImpl(`${env.EDGE_MODEL_BLOB_URL.replace(/\/$/, '')}/${file}.enc`,
                                { headers: { Authorization: `Bearer ${env.BLOB_READ_WRITE_TOKEN}` }, cache: 'no-store' });
    if (!res.ok) throw new Error(`model download failed: HTTP ${res.status}`);
    const bytes = decryptModel(Buffer.from(await res.arrayBuffer()), env.EDGE_MODEL_KEY);
    try { writeFileSync(tmp, bytes); } catch { /* read-only FS: memory cache only */ }
    return bytes;
  }
  if (!env.HF_MODEL_REPO || !env.HF_MODEL_TOKEN) throw new Error('edge models not configured');
  const url = `https://huggingface.co/${env.HF_MODEL_REPO}/resolve/main/${file}`;
  const res = await fetchImpl(url, { headers: { Authorization: `Bearer ${env.HF_MODEL_TOKEN}` }, cache: 'no-store' });
  if (!res.ok) throw new Error(`model download failed: HTTP ${res.status}`);
  const bytes = new Uint8Array(await res.arrayBuffer());
  try { writeFileSync(tmp, bytes); } catch { /* read-only FS: memory cache only */ }
  return bytes;
}

let cached: Promise<EdgeModels> | null = null;

export function loadEdgeModels(): Promise<EdgeModels> {
  if (!cached) {
    cached = (async () => {
      const dir = EDGE_DIR();
      const l1 = await onnxRunner(await privateModelBytes(L1_FILE));
      let l2: TfidfL2 | null = null;
      try { l2 = TfidfL2.fromFile(path.join(dir, 'l2_tfidf_bi_v1.json.gz')); } catch (e) { console.warn('[ml-edge] L2 not loaded:', e); }
      let dict: Record<string, string> = {};
      try { dict = JSON.parse(readFileSync(path.join(dir, 'misconception_dictionary.json'), 'utf8')); } catch { /* optional */ }
      return { l1, l2, dict };
    })();
    cached.catch(() => { cached = null; });
  }
  return cached;
}
