/**
 * RemediAide 2.0 — edge pipeline (D-29): the three layers without a paid server. Same input/output contract as the
 * Python service (`ml/src/remediaide_ml/diagnose.py`, POST /v1/diagnose), so `toMlDiagnosisRows` is reused.
 *   L1 CO-KT ONNX (cokt.ts) → temperature → L2 bilingual TF-IDF (l2_tfidf.ts, only when the item has a MAP question id
 *   and the student wrote a reason) → naive-Bayes fusion → LAC set → defer on doubt (l3.ts).
 * hidden_misconception stays off on this path (threshold not validated for this L2, D-29b). No SHAP reasons on the
 * edge path (the LightGBM explainer is server-only); the UI says so.
 */
import { classifyPerItem } from '@/lib/diagnostic/engine';
import { computeDominantStatus } from '@/lib/diagnosis/compute';
import type { MlPayload, MlResult, MlStudent } from './client';
import { predictQuadrants, type QuadRunner } from './cokt';
import { buildText, type TfidfL2 } from './l2_tfidf';
import { argmax, doubt, fuse, isDoubtful, lacSet, temperature, type P4 } from './l3';
import { QUADRANTS } from './types';

export const EDGE_MODEL_VERSION = 'rmd2-edge-cokt5onnx+l2-tfidf-bi';

export interface EdgeModels {
  l1: QuadRunner;
  l2: TfidfL2 | null;
  dict: Record<string, string>;   // misconception label -> Indonesian description
}

const r4 = (v: number) => Math.round(v * 1e4) / 1e4;

export async function edgeDiagnose(payload: MlPayload, m: EdgeModels): Promise<MlResult> {
  const t0 = Date.now();
  const items = new Map(payload.items.map((it) => [it.question_id, it]));
  const rows = payload.responses
    .map((r, j) => ({ r, j, t: Date.parse(r.answered_at) }))
    .filter(({ r }) => items.has(r.question_id))
    .sort((a, b) => (a.r.student_key < b.r.student_key ? -1 : a.r.student_key > b.r.student_key ? 1 : a.t - b.t || a.j - b.j));
  const byStudent = new Map<string, typeof rows>();
  for (const x of rows) {
    if (!byStudent.has(x.r.student_key)) byStudent.set(x.r.student_key, []);
    byStudent.get(x.r.student_key)!.push(x);
  }
  const students: MlStudent[] = [];
  for (const [sk, g] of Array.from(byStudent.entries())) {
    const p1raw = await predictQuadrants(g.map(({ r, t }) => ({ isCorrect: r.is_correct, chosenOption: r.chosen_option,
                                                                cri: r.cri, answeredAt: t })), m.l1);
    const fused: P4[] = [];
    const perQ: MlStudent['per_question'] = [];
    const ruleStatuses: string[] = [];
    g.forEach(({ r }, i) => {
      const it = items.get(r.question_id)!;
      const p1 = temperature(p1raw[i]);
      let cat3: [number, number, number] | null = null;
      let mis: MlStudent['per_question'][number]['misconception'] = null;
      const expl = (r.explanation ?? '').trim();
      if (m.l2 && it.map_question_id !== null && it.map_question_id !== undefined && expl.length > 0) {
        const out = m.l2.predict(buildText(it.question_text ?? '', r.chosen_option_text ?? r.chosen_option, r.is_correct, expl),
                                 it.map_question_id, r.is_correct);
        cat3 = out.cat3;
        if (out.label && out.label !== 'NA') mis = { label: out.label, label_id: m.dict[out.label] ?? out.label, prob: r4(out.prob) };
      }
      const p = fuse(p1, cat3);
      fused.push(p);
      const rule = classifyPerItem({ itemId: r.question_id, isCorrect: r.is_correct, criValue: r.cri,
                                     responseTimeMs: r.response_time_ms ?? 1e12, tauMinMs: r.tau_min_ms ?? 0 }).status;
      ruleStatuses.push(rule);
      const set = lacSet(p);
      perQ.push({
        question_id: r.question_id,
        quadrant_probs: Object.fromEntries(QUADRANTS.map((q, j) => [q, r4(p[j])])) as MlStudent['per_question'][number]['quadrant_probs'],
        quadrant: QUADRANTS[argmax(p)],
        prediction_set: QUADRANTS.filter((_, j) => set[j]),
        rule_status: rule, misconception: mis, hidden_misconception: false, rapid_guess: rule === 'INVALID',
      });
    });
    const mean = [0, 1, 2, 3].map((j) => fused.reduce((a, p) => a + p[j], 0) / fused.length);
    students.push({
      student_key: sk, per_question: perQ,
      summary: { quadrant: QUADRANTS[argmax(mean)], mastery_prob: r4(mean[0] + mean[1]),
                 deferred: fused.some((p) => isDoubtful(p)), rule_status: computeDominantStatus(ruleStatuses), reasons: [] },
    });
  }
  return { model_version: m.l2 ? EDGE_MODEL_VERSION : EDGE_MODEL_VERSION.replace('l2-tfidf-bi', 'l2-none'), students,
           latency_ms: Date.now() - t0 };
}

export { doubt };
