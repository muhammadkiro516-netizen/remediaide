import { describe, expect, it } from 'vitest';
import { correctionsToCsv, summarizeCorrections, validateCorrection } from '../corrections';
import { isOn } from '../../flags';

describe('teacher corrections (D-36)', () => {
  it('feature flag is off unless explicitly "1"', () => {
    expect(isOn(undefined)).toBe(false);
    expect(isOn('true')).toBe(false);
    expect(isOn('0')).toBe(false);
    expect(isOn('1')).toBe(true);
  });

  it('validates the body and trims the note', () => {
    const ok = validateCorrection({ sessionId: 's', studentId: 'u', kcId: 'q', teacherLabel: 'MISKONSEPSI', note: '  salah tanda  ' });
    expect(ok).toEqual({ ok: true, value: { sessionId: 's', studentId: 'u', kcId: 'q', teacherLabel: 'MISKONSEPSI', note: 'salah tanda' } });
    expect(validateCorrection({ sessionId: 's', studentId: 'u', kcId: 'q', teacherLabel: 'INVALID' }).ok).toBe(false);
    expect(validateCorrection({ sessionId: 's', studentId: 'u', teacherLabel: 'PAHAM_KONSEP' }).ok).toBe(false);
    expect(validateCorrection({ sessionId: 's', studentId: 'u', kcId: 'q', teacherLabel: 'PAHAM_KONSEP', note: 'x'.repeat(201) }).ok).toBe(false);
    expect(validateCorrection(null).ok).toBe(false);
  });

  it('summarises agreement', () => {
    expect(summarizeCorrections([])).toEqual({ n: 0, agreePct: null });
    expect(summarizeCorrections([
      { modelLabel: 'MISKONSEPSI', teacherLabel: 'MISKONSEPSI' }, { modelLabel: 'PAHAM_KONSEP', teacherLabel: 'MISKONSEPSI' },
      { modelLabel: 'TIDAK_PAHAM', teacherLabel: 'TIDAK_PAHAM' },
    ])).toEqual({ n: 3, agreePct: 67 });
  });

  it('exports the CSV format read by teacher_correction_recal.py', () => {
    const csv = correctionsToCsv([{ id: 'c1', teacherId: 't', studentId: 'u', kcId: 'q', modelLabel: 'PAHAM_KONSEP',
      teacherLabel: 'MISKONSEPSI', modelConf: 0.6, deferred: false, note: 'pakai "koma", ya', createdAt: new Date('2026-12-01T00:00:00Z'),
      modelProbs: { PAHAM_KONSEP: 0.6, LUCKY_GUESS: 0.1, MISKONSEPSI: 0.2, TIDAK_PAHAM: 0.1 } }]);
    const [head, row] = csv.trim().split('\n');
    expect(head).toBe('id,teacher_id,student_id,kc_id,model_label,teacher_label,model_conf,deferred,note,created_at,p_P,p_L,p_M,p_T');
    expect(row).toBe('c1,t,u,q,PAHAM_KONSEP,MISKONSEPSI,0.6,false,"pakai ""koma"", ya",2026-12-01T00:00:00.000Z,0.6,0.1,0.2,0.1');
  });
});
