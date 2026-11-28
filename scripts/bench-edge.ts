/**
 * D-29: measure the edge pipeline (L1 CO-KT ONNX fp32 + L2 bilingual TF-IDF + L3) on this machine, without DB or network.
 * Synthetic class: 32 students × the fixture's 15 pilot items (reasons on the 5 key items), repeated 30 times.
 *   EDGE_MODEL_DIR=ml/models/l1_cokt_onnx_v1 npx tsx scripts/bench-edge.ts > ml/reports/tables/E7_edge_latency_local.json
 */
import { readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { performance } from 'node:perf_hooks';
import { edgeDiagnose } from '../src/lib/ml/edge';
import { loadEdgeModels, L1_FILE } from '../src/lib/ml/edge-models';

async function main() {
  const fx = JSON.parse(readFileSync('src/lib/ml/__tests__/fixtures/edge_parity.json', 'utf8'));
  const base = fx.payload.responses.filter((r: { student_key: string }) => r.student_key === fx.payload.responses[0].student_key);
  const responses = Array.from({ length: 32 }, (_, s) => base.map((r: Record<string, unknown>) => ({ ...r, student_key: `s${s}` }))).flat();
  const payload = { ...fx.payload, responses };
  let t0 = performance.now();
  const models = await loadEdgeModels();
  const load = performance.now() - t0;
  const lat: number[] = [];
  for (let i = 0; i < 30; i++) {
    t0 = performance.now();
    await edgeDiagnose(payload, models);
    lat.push(performance.now() - t0);
  }
  lat.sort((a, b) => a - b);
  const q = (p: number) => lat[Math.min(lat.length - 1, Math.floor(p * lat.length))];
  const dir = process.env.EDGE_MODEL_DIR ?? '';
  console.log(JSON.stringify({
    label: 'D-29 jalur edge, CPU laptop (MacBook Air Apple Silicon), Node + onnxruntime-web WASM 1 thread, tanpa DB',
    kelas: '32 siswa x 15 soal, 5 alasan per siswa', n_ulang: lat.length,
    muat_model_ms: Math.round(load), latensi_p50_ms: Math.round(q(0.5)), latensi_p95_ms: Math.round(q(0.95)),
    ukuran_mb: { l1_cokt5_fp32_onnx: +(statSync(join(dir, L1_FILE)).size / 1e6).toFixed(2),
                 l1_cokt5_fp32_onnx_gzip_terenkripsi: +(statSync('models-edge/cokt5_fp32.onnx.enc').size / 1e6).toFixed(2),
                 l2_tfidf_bi_json_gz: +(statSync('models-edge/l2_tfidf_bi_v1.json.gz').size / 1e6).toFixed(2) },
  }, null, 1));
}
main();
