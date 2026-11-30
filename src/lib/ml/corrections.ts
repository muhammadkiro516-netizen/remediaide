/**
 * D-36 teacher corrections: validation, summary and CSV export (pure functions; the API routes do the I/O).
 * The model label/confidence/probabilities are read from the stored MlDiagnosis row on the server, never from the client.
 */
export const CORRECTION_LABELS = ['PAHAM_KONSEP', 'LUCKY_GUESS', 'MISKONSEPSI', 'TIDAK_PAHAM'] as const;
export type CorrectionLabel = (typeof CORRECTION_LABELS)[number];
export const NOTE_MAX = 200;

export interface CorrectionInput {
  sessionId: string;
  studentId: string;
  kcId: string;
  teacherLabel: CorrectionLabel;
  note: string | null;
}

export function validateCorrection(body: unknown): { ok: true; value: CorrectionInput } | { ok: false; error: string } {
  if (!body || typeof body !== 'object') return { ok: false, error: 'Body tidak valid.' };
  const b = body as Record<string, unknown>;
  for (const k of ['sessionId', 'studentId', 'kcId'] as const) {
    if (typeof b[k] !== 'string' || !(b[k] as string).trim()) return { ok: false, error: `${k} wajib diisi.` };
  }
  if (typeof b.teacherLabel !== 'string' || !CORRECTION_LABELS.includes(b.teacherLabel as CorrectionLabel)) {
    return { ok: false, error: 'teacherLabel harus salah satu dari Paham / Tebakan beruntung / Miskonsepsi / Tidak paham.' };
  }
  let note: string | null = null;
  if (b.note != null) {
    if (typeof b.note !== 'string') return { ok: false, error: 'note harus teks.' };
    const t = b.note.trim();
    if (t.length > NOTE_MAX) return { ok: false, error: `Catatan maksimal ${NOTE_MAX} karakter.` };
    note = t || null;
  }
  return { ok: true, value: { sessionId: (b.sessionId as string).trim(), studentId: (b.studentId as string).trim(),
    kcId: (b.kcId as string).trim(), teacherLabel: b.teacherLabel as CorrectionLabel, note } };
}

export interface CorrectionRow {
  id: string;
  teacherId: string;
  studentId: string;
  kcId: string;
  modelLabel: string;
  teacherLabel: string;
  modelConf: number;
  modelProbs: Record<string, number> | null;
  deferred: boolean;
  note: string | null;
  createdAt: Date;
}

export function summarizeCorrections(rows: Pick<CorrectionRow, 'modelLabel' | 'teacherLabel'>[]): { n: number; agreePct: number | null } {
  if (rows.length === 0) return { n: 0, agreePct: null };
  const agree = rows.filter((r) => r.modelLabel === r.teacherLabel).length;
  return { n: rows.length, agreePct: Math.round((100 * agree) / rows.length) };
}

const CSV_COLUMNS = ['id', 'teacher_id', 'student_id', 'kc_id', 'model_label', 'teacher_label', 'model_conf', 'deferred',
  'note', 'created_at', 'p_P', 'p_L', 'p_M', 'p_T'] as const;
const PROB_KEYS = ['PAHAM_KONSEP', 'LUCKY_GUESS', 'MISKONSEPSI', 'TIDAK_PAHAM'];
const esc = (v: string | number | boolean) => {
  const s = String(v);
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

/** Same columns as ml/scripts/teacher_correction_recal.py --corrections (+ class probabilities). */
export function correctionsToCsv(rows: CorrectionRow[]): string {
  const lines = [CSV_COLUMNS.join(',')];
  for (const r of rows) {
    const p = PROB_KEYS.map((k) => (r.modelProbs && typeof r.modelProbs[k] === 'number' ? r.modelProbs[k] : ''));
    lines.push([r.id, r.teacherId, r.studentId, r.kcId, r.modelLabel, r.teacherLabel, r.modelConf, r.deferred, r.note ?? '',
      r.createdAt.toISOString(), ...p].map(esc).join(','));
  }
  return lines.join('\n') + '\n';
}
