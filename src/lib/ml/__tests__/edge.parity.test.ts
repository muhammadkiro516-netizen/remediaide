/**
 * D-29: the TypeScript edge pipeline reproduces the Python reference (ml/scripts/edge_ts_fixture.py,
 * ml/scripts/l2_tfidf_bilingual.py). Locked criteria: L2 top-3 identical ≥ 99% on 500 sentences; L3 conformal sets and
 * defer decisions identical 100%; CO-KT inputs identical. The ONNX run itself is checked only when the private model
 * file is available locally (EDGE_MODEL_DIR); CI has no Eedi-derived weights.
 */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { coktInputs, onnxRunner, predictQuadrants, gapBucket, type QuadRunner } from '../cokt';
import { edgeDiagnose, EDGE_MODEL_VERSION } from '../edge';
import { charWbNgrams, TfidfL2, wordNgrams } from '../l2_tfidf';
import { fuse, isDoubtful, lacSet, priorityArgmax, temperature, type P4 } from '../l3';
import { QUADRANTS } from '../types';

const root = join(__dirname, '../../../..');
const fx = JSON.parse(readFileSync(join(__dirname, 'fixtures/edge_parity.json'), 'utf8'));
const l2fx = JSON.parse(readFileSync(join(__dirname, 'fixtures/l2_tfidf_bi_parity.json'), 'utf8'));
const l2 = TfidfL2.fromFile(join(root, 'models-edge/l2_tfidf_bi_v1.json.gz'));
const dict = JSON.parse(readFileSync(join(root, 'models-edge/misconception_dictionary.json'), 'utf8'));

describe('L2 bilingual TF-IDF (TypeScript vs Python)', () => {
  it('tokenizes like sklearn', () => {
    expect(wordNgrams('Saya pikir 0,5 lebih besar!')).toEqual(['saya', 'pikir', 'lebih', 'besar', 'saya pikir', 'pikir lebih', 'lebih besar']);
    expect(charWbNgrams('ab cde')).toEqual([' ab', 'ab ', ' ab ', ' cd', 'cde', 'de ', ' cde', 'cde ', ' cde ']);
  });

  it('top-3 identical on ≥ 99% of the 500 parity sentences (D-29b)', () => {
    expect(l2fx.length).toBe(500);
    let same = 0;
    let maxDp = 0;
    for (const r of l2fx) {
      const out = l2.predict(r.text, r.question_id, r.prefix === 'True');
      if (JSON.stringify(out.top3) === JSON.stringify(r.top3)) same++;
      maxDp = Math.max(maxDp, Math.abs(out.prob - r.p_top3[0]));
    }
    console.info(`[parity] L2 top-3 identical ${same}/${l2fx.length}, max |dp(top1)| ${maxDp.toExponential(2)}`);
    expect(same / l2fx.length).toBeGreaterThanOrEqual(0.99);
    expect(maxDp).toBeLessThan(1e-3);
  });
});

describe('L1 CO-KT inputs and L3 (TypeScript vs Python)', () => {
  it('builds the same CO-KT input sequences', () => {
    const byStudent = new Map<string, { isCorrect: boolean; chosenOption: string; cri: number; answeredAt: number }[]>();
    const sorted = fx.payload.responses.map((r: Record<string, unknown>, j: number) => ({ r, j }))
      .sort((a: { r: { student_key: string; answered_at: string }; j: number }, b: { r: { student_key: string; answered_at: string }; j: number }) =>
        a.r.student_key.localeCompare(b.r.student_key) || Date.parse(a.r.answered_at) - Date.parse(b.r.answered_at) || a.j - b.j);
    for (const { r } of sorted) {
      if (!byStudent.has(r.student_key)) byStudent.set(r.student_key, []);
      byStudent.get(r.student_key)!.push({ isCorrect: r.is_correct, chosenOption: r.chosen_option, cri: r.cri, answeredAt: Date.parse(r.answered_at) });
    }
    for (const w of fx.inputs) {
      const x = coktInputs(byStudent.get(w.student_key)!);
      expect(x).toEqual({ corr: w.corr, opt: w.opt, cri: w.cri, gap: w.gap });
    }
  });

  it('gap buckets follow np.digitize(GAP_EDGES) + 1', () => {
    expect([null, 0, 0.04, 0.05, 1, 30, 1000].map(gapBucket)).toEqual([0, 2, 2, 3, 4, 7, 10]);
  });

  it('temperature, fusion, LAC sets and defer are identical to Python (100%)', () => {
    for (const r of fx.rows) {
      const p1 = temperature(r.p1_torch_raw);
      p1.forEach((v: number, j: number) => expect(Math.abs(v - r.p1_calibrated[j])).toBeLessThan(1e-6));
      const p = fuse(p1, r.l2 ? r.l2.cat3 : null);
      p.forEach((v: number, j: number) => expect(Math.abs(v - r.fused[j])).toBeLessThan(1e-6));
      const set = lacSet(p);
      expect(QUADRANTS.filter((_, j) => set[j])).toEqual(r.prediction_set);
      expect(isDoubtful(p)).toBe(r.defer);
    }
  });

  it('end-to-end edgeDiagnose with the reference L1 probabilities matches Python decisions', async () => {
    const byKey = new Map<string, number[][]>();
    for (const r of fx.rows) {
      if (!byKey.has(r.student_key)) byKey.set(r.student_key, []);
      byKey.get(r.student_key)!.push(r.p1_torch_raw);
    }
    const keys = Array.from(byKey.keys()).sort();
    let call = 0;
    const runner: QuadRunner = { run: async (x) => byKey.get(keys[call++])!.slice(0, x.corr.length) as P4[] };
    const out = await edgeDiagnose(fx.payload, { l1: runner, l2, dict });
    expect(out.model_version).toBe(EDGE_MODEL_VERSION);
    const flat = out.students.flatMap((s) => s.per_question.map((q) => ({ s: s.student_key, q })));
    expect(flat.length).toBe(fx.rows.length);
    flat.forEach(({ s, q }, i) => {
      const r = fx.rows[i];
      expect(s).toBe(r.student_key);
      expect(q.question_id).toBe(r.question_id);
      expect(q.quadrant).toBe(r.quadrant);
      expect(q.prediction_set).toEqual(r.prediction_set);
      if (r.l2) {
        const lab = r.l2.top_class.split(':').slice(1).join(':');
        if (lab !== 'NA') expect(q.misconception?.label).toBe(lab);
      }
    });
    for (const s of out.students) {
      const rows = fx.rows.filter((r: { student_key: string }) => r.student_key === s.student_key);
      expect(s.summary.deferred).toBe(rows.some((r: { defer: boolean }) => r.defer));
    }
  });

  it('misconception priority (D-32) moves borderline cases to MISKONSEPSI only', () => {
    expect(priorityArgmax([0.3, 0.1, 0.25, 0.35])).toBe(2);
    expect(priorityArgmax([0.6, 0.1, 0.2, 0.1])).toBe(0);
  });
});

const dir = process.env.EDGE_MODEL_DIR ?? join(root, 'ml/models/l1_cokt_onnx_v1');
const haveOnnx = existsSync(join(dir, 'cokt5_fp32.onnx'));

describe('CO-KT ONNX in onnxruntime-web (local only)', () => {
  // Production model is fp32 (D-29d): the D-29 fp32 criterion against PyTorch applies, |Δp| ≤ 1e-4 (and argmax identical).
  it.skipIf(!haveOnnx)('meets the D-29 fp32 parity criterion in onnxruntime-web', async () => {
    const runner = await onnxRunner(new Uint8Array(readFileSync(join(dir, 'cokt5_fp32.onnx'))));
    const keys = Array.from(new Set(fx.rows.map((r: { student_key: string }) => r.student_key))).sort() as string[];
    let maxTorch = 0;
    let maxOrt = 0;
    let agree = 0;
    let n = 0;
    for (const k of keys) {
      const rows = fx.rows.filter((r: { student_key: string }) => r.student_key === k);
      const steps = fx.payload.responses.filter((r: { student_key: string }) => r.student_key === k)
        .map((r: Record<string, unknown>, j: number) => ({ r, j }))
        .sort((a: { r: { answered_at: string }; j: number }, b: { r: { answered_at: string }; j: number }) => Date.parse(a.r.answered_at) - Date.parse(b.r.answered_at) || a.j - b.j)
        .map(({ r }: { r: Record<string, unknown> }) => ({ isCorrect: r.is_correct as boolean, chosenOption: r.chosen_option as string, cri: r.cri as number, answeredAt: Date.parse(r.answered_at as string) }));
      const p = await predictQuadrants(steps, runner);
      p.forEach((v, i) => {
        v.forEach((x, j) => {
          maxTorch = Math.max(maxTorch, Math.abs(x - rows[i].p1_torch_raw[j]));
          maxOrt = Math.max(maxOrt, Math.abs(x - rows[i].p1_onnx_int8_raw[j]));
        });
        const am = (a: number[]) => a.indexOf(Math.max(...a));
        n++;
        if (am(v) === am(rows[i].p1_torch_raw)) agree++;
      });
    }
    console.info(`[parity] onnxruntime-web fp32: max|dp| vs torch ${maxTorch.toExponential(2)}, argmax ${agree}/${n} (int8 python ORT ref ${maxOrt.toExponential(2)})`);
    expect(maxTorch).toBeLessThanOrEqual(1e-4);
    expect(agree).toBe(n);
  }, 60000);
});
