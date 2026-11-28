/**
 * RemediAide 2.0 — shape MlDiagnosis rows for the teacher dashboard "Mode AI" (05_INTEGRATION_SPEC §6).
 * Pure functions (unit-tested): per-student view, the "Perlu dicek guru" queue and AI groups per named misconception.
 */
import { QUADRANTS, type Quadrant } from './types';
import { priorityArgmax } from './l3';

export interface MlRow {
  id: string;
  studentId: string;
  anonymousLabel: string;
  questionId: string | null;
  questionOrder?: number | null;   // itemOrder of the question (display only)
  quadrantProbs: Record<string, number>;
  quadrant: string;
  masteryProb: number;
  misconceptionLabel: string | null;
  misconceptionProb: number | null;
  hiddenMisconception: boolean;
  predictionSet: string[];
  deferred: boolean;
  reasons: { text: string; impact: number }[];
  ruleStatus: string;
  modelVersion: string;
}

export interface MlStudentView {
  studentId: string;
  anonymousLabel: string;
  summaryId: string | null;
  quadrant: string;
  masteryProb: number;
  deferred: boolean;
  hiddenMisconception: boolean;
  ruleStatus: string;
  reasons: { text: string; impact: number }[];
  doubt: number;                // max over questions of 1 - max quadrant probability
  perQuestion: MlRow[];
}

export interface MlView {
  available: boolean;
  modelVersion: string | null;
  priority: boolean;            // D-32 "Utamakan menangkap miskonsepsi" applied
  edge: boolean;                // computed by the edge pipeline (D-29), not the full server model
  students: MlStudentView[];
  queue: MlStudentView[];       // deferred or hidden misconception, most doubtful first
  groups: { misconception: string; members: string[] }[];
}

const doubtOf = (r: MlRow) => 1 - Math.max(...QUADRANTS.map((q: Quadrant) => Number(r.quadrantProbs?.[q] ?? 0)));

const probsOf = (r: MlRow) => QUADRANTS.map((q: Quadrant) => Number(r.quadrantProbs?.[q] ?? 0));

/** D-32: re-decide quadrants with argmax(p · w), w_M = 1.5, from the stored (fused) probabilities. */
export function applyPriority(rows: MlRow[]): MlRow[] {
  const perQ = rows.map((r) => {
    if (r.questionId === null) return r;
    const p = probsOf(r);
    return p.some((v) => v > 0) ? { ...r, quadrant: QUADRANTS[priorityArgmax(p)] } : r;
  });
  const byStudent = new Map<string, number[][]>();
  for (const r of perQ) if (r.questionId !== null) {
    if (!byStudent.has(r.studentId)) byStudent.set(r.studentId, []);
    byStudent.get(r.studentId)!.push(probsOf(r));
  }
  return perQ.map((r) => {
    const ps = byStudent.get(r.studentId);
    if (r.questionId !== null || !ps?.length) return r;
    const mean = QUADRANTS.map((_, j) => ps.reduce((a, p) => a + p[j], 0) / ps.length);
    return { ...r, quadrant: QUADRANTS[priorityArgmax(mean)] };
  });
}

export function buildMlView(rowsIn: MlRow[], opts: { priority?: boolean } = {}): MlView {
  const priority = Boolean(opts.priority);
  if (rowsIn.length === 0) return { available: false, modelVersion: null, priority, edge: false, students: [], queue: [], groups: [] };
  const rows = priority ? applyPriority(rowsIn) : rowsIn;
  const byStudent = new Map<string, MlRow[]>();
  for (const r of rows) {
    if (!byStudent.has(r.studentId)) byStudent.set(r.studentId, []);
    byStudent.get(r.studentId)!.push(r);
  }
  const students: MlStudentView[] = [];
  for (const [studentId, rs] of Array.from(byStudent.entries())) {
    const summary = rs.find((r) => r.questionId === null) ?? null;
    const perQuestion = rs.filter((r) => r.questionId !== null)
      .sort((a, b) => (a.questionOrder ?? 0) - (b.questionOrder ?? 0));
    students.push({
      studentId,
      anonymousLabel: rs[0].anonymousLabel,
      summaryId: summary?.id ?? null,
      quadrant: summary?.quadrant ?? perQuestion[0]?.quadrant ?? 'TIDAK_PAHAM',
      masteryProb: summary?.masteryProb ?? 0,
      deferred: summary?.deferred ?? false,
      hiddenMisconception: perQuestion.some((r) => r.hiddenMisconception),
      ruleStatus: summary?.ruleStatus ?? '',
      reasons: (summary?.reasons ?? []).slice(0, 3),
      doubt: perQuestion.length ? Math.max(...perQuestion.map(doubtOf)) : 0,
      perQuestion,
    });
  }
  students.sort((a, b) => a.anonymousLabel.localeCompare(b.anonymousLabel));
  const queue = students.filter((s) => s.deferred || s.hiddenMisconception).sort((a, b) => b.doubt - a.doubt);
  const groupMap = new Map<string, Set<string>>();
  for (const s of students) {
    for (const r of s.perQuestion) {
      if (r.misconceptionLabel && (r.quadrant === 'MISKONSEPSI' || r.hiddenMisconception)) {
        if (!groupMap.has(r.misconceptionLabel)) groupMap.set(r.misconceptionLabel, new Set());
        groupMap.get(r.misconceptionLabel)!.add(s.anonymousLabel);
      }
    }
  }
  const groups = Array.from(groupMap.entries())
    .map(([misconception, set]) => ({ misconception, members: Array.from(set).sort() }))
    .sort((a, b) => b.members.length - a.members.length);
  const modelVersion = rows[0].modelVersion;
  return { available: true, modelVersion, priority, edge: modelVersion.startsWith('rmd2-edge'), students, queue, groups };
}

export const FEEDBACK_ACTIONS = ['ACCEPT', 'CHANGE_QUADRANT', 'CHANGE_MISCONCEPTION', 'NOT_SURE'] as const;
export type FeedbackAction = (typeof FEEDBACK_ACTIONS)[number];

export function validateFeedback(body: unknown): { ok: true; mlDiagnosisId: string; action: FeedbackAction; newValue: string | null }
  | { ok: false; message: string } {
  if (!body || typeof body !== 'object') return { ok: false, message: 'Body tidak valid.' };
  const b = body as Record<string, unknown>;
  if (typeof b.mlDiagnosisId !== 'string' || !b.mlDiagnosisId) return { ok: false, message: 'mlDiagnosisId diperlukan.' };
  if (!FEEDBACK_ACTIONS.includes(b.action as FeedbackAction)) return { ok: false, message: 'action tidak dikenal.' };
  const action = b.action as FeedbackAction;
  let newValue: string | null = null;
  if (action === 'CHANGE_QUADRANT') {
    if (!QUADRANTS.includes(b.newValue as Quadrant)) return { ok: false, message: 'newValue harus kuadran yang valid.' };
    newValue = b.newValue as string;
  } else if (action === 'CHANGE_MISCONCEPTION') {
    if (typeof b.newValue !== 'string' || !b.newValue.trim() || b.newValue.length > 120) {
      return { ok: false, message: 'newValue (nama miskonsepsi) wajib, maks 120 karakter.' };
    }
    newValue = b.newValue.trim();
  }
  return { ok: true, mlDiagnosisId: b.mlDiagnosisId, action, newValue };
}
