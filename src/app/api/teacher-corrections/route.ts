/**
 * D-36 teacher corrections (behind NEXT_PUBLIC_FF_TEACHER_CORRECTION; 404 when the flag is off).
 * POST /api/teacher-corrections            { sessionId, studentId, kcId, teacherLabel, note? }  → upsert
 * GET  /api/teacher-corrections?sessionId= → { summary: { n, agreePct }, items: [{ studentId, kcId, teacherLabel }] }
 * Only the teacher who owns the session can write. The model label, confidence, probabilities and deferral are taken
 * from the stored MlDiagnosis row (never from the client). Judge accounts are blocked from POST by the middleware.
 */
import { NextRequest, NextResponse } from 'next/server';
import { requireTeacherSession } from '@/lib/auth/session';
import { prisma } from '@/lib/db/client';
import { teacherCorrectionEnabled } from '@/lib/flags';
import { summarizeCorrections, validateCorrection } from '@/lib/ml/corrections';

const notFound = () => NextResponse.json({ success: false, error: { code: 'NOT_FOUND', message: 'Tidak ditemukan.' } }, { status: 404 });

async function teacher() {
  try {
    return { session: await requireTeacherSession() };
  } catch (err) {
    if (err instanceof NextResponse) return { error: err };
    throw err;
  }
}

export async function POST(request: NextRequest) {
  if (!teacherCorrectionEnabled()) return notFound();
  const t = await teacher();
  if (t.error) return t.error;
  const session = t.session!;
  const v = validateCorrection(await request.json().catch(() => null));
  if (!v.ok) return NextResponse.json({ success: false, error: { code: 'VALIDATION_ERROR', message: v.error } }, { status: 422 });
  const { sessionId, studentId, kcId, teacherLabel, note } = v.value;
  const pin = await prisma.sessionPin.findFirst({
    where: { id: sessionId, schoolId: session.schoolId }, select: { id: true, test: { select: { teacherId: true } } },
  });
  if (!pin) return notFound();
  if (pin.test.teacherId !== session.userId) {
    return NextResponse.json({ success: false, error: { code: 'FORBIDDEN', message: 'Hanya guru pemilik sesi.' } }, { status: 403 });
  }
  const diag = await prisma.mlDiagnosis.findFirst({
    where: { sessionPinId: sessionId, studentId, questionId: kcId, schoolId: session.schoolId },
    select: { quadrant: true, quadrantProbs: true, deferred: true },
  });
  if (!diag) return notFound();
  const probs = (diag.quadrantProbs ?? {}) as Record<string, number>;
  const modelConf = Math.max(0, ...Object.values(probs).filter((x) => typeof x === 'number'));
  const data = { modelLabel: diag.quadrant, teacherLabel, modelConf, modelProbs: probs, deferred: diag.deferred, note };
  const row = await prisma.teacherCorrection.upsert({
    where: { sessionPinId_studentId_kcId_teacherId: { sessionPinId: sessionId, studentId, kcId, teacherId: session.userId } },
    update: data,
    create: { ...data, schoolId: session.schoolId, sessionPinId: sessionId, teacherId: session.userId, studentId, kcId },
    select: { id: true, modelLabel: true, teacherLabel: true },
  });
  return NextResponse.json({ success: true, data: { ...row, agree: row.modelLabel === row.teacherLabel } });
}

export async function GET(request: NextRequest) {
  if (!teacherCorrectionEnabled()) return notFound();
  const t = await teacher();
  if (t.error) return t.error;
  const session = t.session!;
  const sessionId = request.nextUrl.searchParams.get('sessionId');
  if (!sessionId) return NextResponse.json({ success: false, error: { code: 'VALIDATION_ERROR', message: 'sessionId wajib.' } }, { status: 422 });
  const rows = await prisma.teacherCorrection.findMany({
    where: { sessionPinId: sessionId, schoolId: session.schoolId },
    select: { studentId: true, kcId: true, teacherLabel: true, modelLabel: true },
  });
  return NextResponse.json({ success: true, data: { summary: summarizeCorrections(rows),
    items: rows.map((r) => ({ studentId: r.studentId, kcId: r.kcId, teacherLabel: r.teacherLabel })) } });
}
