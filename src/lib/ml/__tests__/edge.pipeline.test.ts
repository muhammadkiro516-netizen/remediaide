/** D-29: pipeline path selection (service → edge → none) and the edge path's failure behaviour (v1 results kept). */
import { beforeEach, describe, expect, it, vi } from 'vitest';

const m = vi.hoisted(() => ({
  responseFind: vi.fn(), variantFind: vi.fn(), questionFind: vi.fn(), mlDelete: vi.fn(), mlCreate: vi.fn(), tx: vi.fn(),
}));
vi.mock('@/lib/db/client', () => ({
  prisma: {
    response: { findMany: m.responseFind },
    itemVariant: { findMany: m.variantFind },
    question: { findMany: m.questionFind },
    mlDiagnosis: { deleteMany: m.mlDelete, createMany: m.mlCreate },
    $transaction: m.tx,
  },
}));

import type { MlPayload, MlResult } from '../client';
import { edgeConfigured } from '../edge-models';
import { optionList, runMlDiagnosis, selectMlPath } from '../pipeline';

const probs = { PAHAM_KONSEP: 0.2, LUCKY_GUESS: 0.1, MISKONSEPSI: 0.4, TIDAK_PAHAM: 0.3 };

beforeEach(() => {
  vi.clearAllMocks();
  m.responseFind.mockResolvedValue([{ studentId: 'stu-1', chosenOptionKey: 'B', criValue: 4, responseTimeMs: 9000,
    itemVariantId: 'v-1', explanation: 'karena angkanya lebih panjang', submittedAt: new Date('2026-11-28T08:00:00Z') }]);
  m.variantFind.mockResolvedValue([{ id: 'v-1', questionId: 'q-1', correctOptionKey: 'A', tauMinSeconds: 4,
    renderedText: 'Mana yang terbesar?', renderedOptions: [{ key: 'A', text: '6,2' }, { key: 'B', text: '6,079' }] }]);
  m.questionFind.mockResolvedValue([{ id: 'q-1', templateText: 'Mana yang terbesar?', mapQuestionId: 32835 }]);
  m.tx.mockResolvedValue([]);
  vi.spyOn(console, 'warn').mockImplementation(() => {});
  vi.spyOn(console, 'info').mockImplementation(() => {});
});

describe('selectMlPath (D-29)', () => {
  it.each([
    [{}, 'none'],
    [{ ML_SERVICE_URL: 'http://ml' }, 'service'],
    [{ ML_SERVICE_URL: 'http://ml', EDGE_MODEL_DIR: '/m' }, 'service'],
    [{ EDGE_MODEL_DIR: '/m' }, 'edge'],
    [{ HF_MODEL_REPO: 'org/repo', HF_MODEL_TOKEN: 't' }, 'edge'],
    [{ HF_MODEL_REPO: 'org/repo' }, 'none'],
    [{ HF_MODEL_REPO: 'org/repo', HF_MODEL_TOKEN: 't', ML_EDGE: 'off' }, 'none'],
  ])('%j → %s', (env, want) => {
    expect(selectMlPath(env as NodeJS.ProcessEnv)).toBe(want);
  });

  it('edgeConfigured never needs the token value itself to be logged', () => {
    expect(edgeConfigured({ HF_MODEL_REPO: 'a/b', HF_MODEL_TOKEN: 'x' } as unknown as NodeJS.ProcessEnv)).toBe(true);
  });
});

describe('runMlDiagnosis on the edge path', () => {
  it('writes MlDiagnosis rows without a configured salt (in-process pseudonymisation)', async () => {
    let seen: MlPayload | null = null;
    const edge = vi.fn(async (p: MlPayload): Promise<MlResult> => {
      seen = p;
      return { model_version: 'rmd2-edge-cokt5onnx+l2-tfidf-bi', latency_ms: 5, students: [{
        student_key: p.responses[0].student_key,
        per_question: [{ question_id: 'q-1', quadrant_probs: probs, quadrant: 'MISKONSEPSI', prediction_set: ['MISKONSEPSI', 'TIDAK_PAHAM'],
                         rule_status: 'MISKONSEPSI', misconception: { label: 'Longer_is_bigger', label_id: 'Angka lebih panjang dianggap lebih besar', prob: 0.7 },
                         hidden_misconception: false, rapid_guess: false }],
        summary: { quadrant: 'MISKONSEPSI', mastery_prob: 0.3, deferred: true, rule_status: 'MISKONSEPSI', reasons: [] },
      }] };
    });
    const n = await runMlDiagnosis('s-1', 'sch-1', { edge, env: {} as NodeJS.ProcessEnv });
    expect(n).toBe(2);
    expect(JSON.stringify(seen)).not.toContain('stu-1');
    const rows = m.mlCreate.mock.calls[0][0].data;
    expect(rows[0]).toMatchObject({ studentId: 'stu-1', modelVersion: 'rmd2-edge-cokt5onnx+l2-tfidf-bi',
                                    predictionSet: ['MISKONSEPSI', 'TIDAK_PAHAM'], misconceptionLabel: 'Angka lebih panjang dianggap lebih besar' });
    expect(rows[1]).toMatchObject({ questionId: null, deferred: true });
  });

  it('keeps v1 results (returns 0, no throw) when the edge models fail', async () => {
    const edge = vi.fn().mockRejectedValue(new Error('model download failed: HTTP 401'));
    await expect(runMlDiagnosis('s-1', 'sch-1', { edge, env: {} as NodeJS.ProcessEnv })).resolves.toBe(0);
    expect(m.mlCreate).not.toHaveBeenCalled();
  });

  it('prefers the full service when ML_SERVICE_URL is set', async () => {
    const edge = vi.fn();
    const f = vi.fn().mockResolvedValue({ ok: false, status: 500, json: async () => ({}) });
    await runMlDiagnosis('s-1', 'sch-1', { url: 'http://ml', salt: 's', edge, fetchImpl: f as unknown as typeof fetch });
    expect(f).toHaveBeenCalled();
    expect(edge).not.toHaveBeenCalled();
  });
});

describe('private model store (D-29c)', () => {
  it('downloads the encrypted model from the private Blob store and decrypts it; a wrong key fails', async () => {
    const { createCipheriv, randomBytes } = await import('node:crypto');
    const { gzipSync } = await import('node:zlib');
    const { privateModelBytes } = await import('../edge-models');
    const { rmSync } = await import('node:fs');
    for (const n of ['unit_test_model', 'unit_test_model2']) rmSync(`/tmp/rmd2-${n}.onnx`, { force: true });
    const key = randomBytes(32);
    const plain = Buffer.from('onnx-bytes-for-test');
    const iv = randomBytes(12);
    const c = createCipheriv('aes-256-gcm', key, iv);
    const ct = Buffer.concat([c.update(gzipSync(plain)), c.final()]);
    const blob = Buffer.concat([Buffer.from('RMD2ENC1'), iv, c.getAuthTag(), ct]);
    const f = vi.fn().mockResolvedValue({ ok: true, status: 200, arrayBuffer: async () => blob });
    const env = { EDGE_MODEL_KEY: key.toString('hex'), EDGE_MODEL_BLOB_URL: 'https://x.private.blob.vercel-storage.com/edge',
                  BLOB_READ_WRITE_TOKEN: 'tok' } as unknown as NodeJS.ProcessEnv;
    const out = await privateModelBytes('unit_test_model.onnx', env, f as unknown as typeof fetch);
    expect(Buffer.from(out).toString()).toBe('onnx-bytes-for-test');
    expect(f.mock.calls[0][0]).toBe('https://x.private.blob.vercel-storage.com/edge/unit_test_model.onnx.enc');
    expect((f.mock.calls[0][1] as RequestInit).headers).toEqual({ Authorization: 'Bearer tok' });
    const bad = { ...env, EDGE_MODEL_KEY: randomBytes(32).toString('hex') } as unknown as NodeJS.ProcessEnv;
    await expect(privateModelBytes('unit_test_model2.onnx', bad, f as unknown as typeof fetch)).rejects.toThrow();
    for (const n of ['unit_test_model', 'unit_test_model2']) rmSync(`/tmp/rmd2-${n}.onnx`, { force: true });
  });
});

describe('optionList', () => {
  it('reads both stored option formats', () => {
    expect(optionList([{ key: 'A', text: '6,2' }])).toEqual([{ key: 'A', text: '6,2' }]);
    expect(optionList({ A: '1/3', B: '3/6' })).toEqual([{ key: 'A', text: '1/3' }, { key: 'B', text: '3/6' }]);
    expect(optionList(null)).toEqual([]);
  });
});
