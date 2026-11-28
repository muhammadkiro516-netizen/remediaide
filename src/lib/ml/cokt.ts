/**
 * RemediAide 2.0 — edge Layer 1 (D-29): CO-KT ensemble (5 seeds, D-18) exported to ONNX (ml/scripts/export_cokt_onnx.py)
 * and run with onnxruntime-web (WASM) inside the Node route. Inputs mirror ml/src/remediaide_ml/l1/cokt.py
 * build_sequences + bundle.py _session_frame: web question/KC ids are not Eedi ids, so q = kc = 0 (unknown), with an
 * explicit padding mask; windows of 200 steps (stride 200), positions restart in each window.
 * Output per response: seed-mean softmax of the future-quadrant head (P, L, M, T), before temperature.
 */
import type { P4 } from './l3';

export const MAX_LEN = 200;
const GAP_EDGES = [0, 0.05, 0.5, 2, 8, 24, 72, 168, 720]; // hours
const OPTION_IDX: Record<string, number> = { A: 1, B: 2, C: 3, D: 4 };

export interface CoktStep {
  isCorrect: boolean;
  chosenOption: string;
  cri: number;              // 0..5
  answeredAt: number;       // epoch ms
}

/** np.digitize(h, GAP_EDGES) + 1, 0 for the first step (no previous answer). */
export function gapBucket(hours: number | null): number {
  if (hours === null || Number.isNaN(hours)) return 0;
  let i = 0;
  while (i < GAP_EDGES.length && hours >= GAP_EDGES[i]) i++;
  return Math.min(i + 1, GAP_EDGES.length + 1);
}

export interface CoktInputs { corr: number[]; opt: number[]; cri: number[]; gap: number[] }

/** Steps must already be time-ordered (answered_at, then input order), as diagnose._frame does. */
export function coktInputs(steps: CoktStep[]): CoktInputs {
  const out: CoktInputs = { corr: [], opt: [], cri: [], gap: [] };
  steps.forEach((s, i) => {
    out.corr.push(s.isCorrect ? 1 : 0);
    const o = OPTION_IDX[String(s.chosenOption).toUpperCase()] ?? 1;
    out.opt.push(Math.min(Math.max(o - 1, 0), 3));
    out.cri.push(Math.min(Math.max(Math.round(s.cri), 0), 5));
    out.gap.push(i === 0 ? 0 : gapBucket((s.answeredAt - steps[i - 1].answeredAt) / 3_600_000));
  });
  return out;
}

export interface QuadRunner {
  /** Runs one window (length ≤ MAX_LEN, no padding) and returns T × 4 probabilities. */
  run(x: CoktInputs): Promise<P4[]>;
}

export async function predictQuadrants(steps: CoktStep[], runner: QuadRunner): Promise<P4[]> {
  const x = coktInputs(steps);
  const out: P4[] = [];
  for (let s = 0; s < steps.length; s += MAX_LEN) {
    const w = { corr: x.corr.slice(s, s + MAX_LEN), opt: x.opt.slice(s, s + MAX_LEN), cri: x.cri.slice(s, s + MAX_LEN),
                gap: x.gap.slice(s, s + MAX_LEN) };
    out.push(...(await runner.run(w)));
  }
  return out.map((p) => {
    const sum = p[0] + p[1] + p[2] + p[3];
    return p.map((v) => v / sum) as P4;
  });
}

type Ort = typeof import('onnxruntime-web');

/** onnxruntime-web runner (Node or browser). `model` is the ONNX bytes. */
export async function onnxRunner(model: Uint8Array, ortImpl?: Ort): Promise<QuadRunner> {
  const ort = ortImpl ?? (await import('onnxruntime-web'));
  ort.env.wasm.numThreads = 1;
  const sess = await ort.InferenceSession.create(model);
  return {
    async run(x) {
      const T = x.corr.length;
      const i64 = (a: number[]) => new ort.Tensor('int64', BigInt64Array.from(a.map((v) => BigInt(v))), [1, T]);
      const zeros = new Array<number>(T).fill(0);
      const out = await sess.run({
        q: i64(zeros), kc: i64(zeros), corr: i64(x.corr), opt: i64(x.opt), cri: i64(x.cri), gap: i64(x.gap),
        pad: new ort.Tensor('bool', new Uint8Array(T), [1, T]),
      });
      const d = out.quad_probs.data as Float32Array;
      return Array.from({ length: T }, (_, t) => [d[4 * t], d[4 * t + 1], d[4 * t + 2], d[4 * t + 3]] as P4);
    },
  };
}
