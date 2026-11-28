/**
 * Recompute ONLY the stored ML results of the judge demo class (session "demo-session-hasil") with the full model
 * (rmd2-cokt5+l2-mdeberta) after the option-text fix in buildMlPayload (28 Nov 2026: L2 used to receive the option
 * letter instead of the answer text for object-format options). Responses, v1 results, groups and the judge account are
 * not touched. Idempotent: MlFeedback + MlDiagnosis of that session are replaced in one transaction.
 *
 *   # 1) start the full ML service from ml/:  RA_L2_LANG=id .venv/bin/uvicorn service.app:app --port 8765
 *   # 2) then, from the repo root:
 *   ML_SERVICE_URL=http://127.0.0.1:8765 npx tsx --env-file=.env scripts/recompute-demo-class.ts
 * Options: DEMO_SESSION_ID (default demo-session-hasil), EXPECT_MODEL (default rmd2-cokt5+l2-mdeberta), DRY_RUN=1.
 * Prints a check of the named misconceptions against the misconception each synthetic reason was sampled for
 * (docs/cac/demo/demo_explanations.json). Never prints student text.
 */
import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { prisma } from '../src/lib/db/client';
import { callMlService } from '../src/lib/ml/client';
import { buildMlPayload, toMlDiagnosisRows } from '../src/lib/ml/pipeline';

const SID = process.env.DEMO_SESSION_ID ?? 'demo-session-hasil';
const EXPECT = process.env.EXPECT_MODEL ?? 'rmd2-cokt5+l2-mdeberta';

async function main() {
  const url = process.env.ML_SERVICE_URL;
  if (!url) throw new Error('ML_SERVICE_URL wajib (layanan ML penuh lokal).');
  const session = await prisma.sessionPin.findUnique({ where: { id: SID }, select: { id: true, schoolId: true } });
  if (!session) throw new Error(`Sesi ${SID} tidak ditemukan.`);
  const salt = process.env.RESEARCH_EXPORT_SALT ?? randomBytes(16).toString('hex');
  const built = await buildMlPayload(SID, salt);
  if (!built) throw new Error('Sesi tidak punya jawaban.');
  const letterOnly = built.payload.responses.filter((r) => /^[A-D]$/.test(r.chosen_option_text ?? '')).length;
  const result = await callMlService(built.payload, { url, timeoutMs: 600_000 });
  if (!result) throw new Error('Layanan ML gagal atau tidak bisa dihubungi.');
  if (result.model_version !== EXPECT) throw new Error(`Model ${result.model_version}, bukan ${EXPECT}.`);
  const rows = toMlDiagnosisRows(result, SID, session.schoolId, built.keyToStudent);

  // sanity check: named misconception vs the misconception the synthetic reason was sampled for
  const expl = JSON.parse(readFileSync(resolve(process.cwd(), 'docs/cac/demo/demo_explanations.json'), 'utf8'));
  const dict: Record<string, string> = JSON.parse(readFileSync(resolve(process.cwd(), 'models-edge/misconception_dictionary.json'), 'utf8'));
  const intended = new Map<string, string>();
  for (const q of Object.values(expl.questions ?? {}) as { by_option: Record<string, Record<string, { text: string; misconception: string }[]>> }[]) {
    for (const byCat of Object.values(q.by_option)) for (const list of Object.values(byCat)) for (const r of list) {
      if (r.misconception && r.misconception !== 'NA') intended.set(r.text.trim(), r.misconception);
    }
  }
  let withIntended = 0;
  let match = 0;
  let namedTotal = 0;
  const named = new Map<string, number>();
  const byKey = new Map(result.students.map((s) => [s.student_key, s]));
  for (const r of built.payload.responses) {
    const want = intended.get((r.explanation ?? '').trim());
    const q = byKey.get(r.student_key)?.per_question.find((p) => p.question_id === r.question_id);
    const got = q?.misconception?.label;
    if (got) { namedTotal++; named.set(q!.misconception!.label_id, (named.get(q!.misconception!.label_id) ?? 0) + 1); }
    if (want) {
      withIntended++;
      if (got === want || dict[want] === q?.misconception?.label_id) match++;
    }
  }
  console.log(JSON.stringify({
    session: SID, model: result.model_version, responses: built.payload.responses.length,
    letterOnlyAnswerTexts: letterOnly,
    mlRows: rows.length, deferredStudents: rows.filter((r) => r.questionId === null && r.deferred).length,
    reasonsWithIntendedMisconception: withIntended, namedAsIntended: match, namedTotal,
    precisionNamed: namedTotal ? +(match / namedTotal).toFixed(3) : null,
    topNamed: Array.from(named.entries()).sort((a, b) => b[1] - a[1]).slice(0, 8),
  }, null, 1));
  if (process.env.DRY_RUN === '1') { console.log('DRY_RUN=1: tidak menulis.'); return; }
  await prisma.$transaction([
    prisma.mlFeedback.deleteMany({ where: { diagnosis: { sessionPinId: SID } } }),
    prisma.mlDiagnosis.deleteMany({ where: { sessionPinId: SID } }),
    prisma.mlDiagnosis.createMany({ data: rows }),
  ]);
  console.log(`Ditulis ulang: ${rows.length} baris MlDiagnosis untuk ${SID}.`);
}

main().catch((e) => { console.error(e instanceof Error ? e.message : e); process.exit(1); })
  .finally(() => prisma.$disconnect());
