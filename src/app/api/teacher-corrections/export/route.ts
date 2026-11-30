/**
 * GET /api/teacher-corrections/export?sessionId= — CSV for ml/scripts/teacher_correction_recal.py (D-36).
 * Teacher who owns the session only; behind NEXT_PUBLIC_FF_TEACHER_CORRECTION. Judge accounts are blocked (/export).
 */
import { NextRequest, NextResponse } from 'next/server';
import { requireTeacherSession } from '@/lib/auth/session';
import { prisma } from '@/lib/db/client';
import { teacherCorrectionEnabled } from '@/lib/flags';
import { correctionsToCsv } from '@/lib/ml/corrections';

export async function GET(request: NextRequest) {
  if (!teacherCorrectionEnabled()) {
    return NextResponse.json({ success: false, error: { code: 'NOT_FOUND', message: 'Tidak ditemukan.' } }, { status: 404 });
  }
  let session;
  try {
    session = await requireTeacherSession();
  } catch (err) {
    if (err instanceof NextResponse) return err;
    throw err;
  }
  const sessionId = request.nextUrl.searchParams.get('sessionId') ?? '';
  const pin = await prisma.sessionPin.findFirst({
    where: { id: sessionId, schoolId: session.schoolId }, select: { test: { select: { teacherId: true } } },
  });
  if (!pin || pin.test.teacherId !== session.userId) {
    return NextResponse.json({ success: false, error: { code: 'FORBIDDEN', message: 'Hanya guru pemilik sesi.' } }, { status: 403 });
  }
  const rows = await prisma.teacherCorrection.findMany({ where: { sessionPinId: sessionId, schoolId: session.schoolId },
    orderBy: { createdAt: 'asc' } });
  const csv = correctionsToCsv(rows.map((r) => ({ ...r, modelProbs: (r.modelProbs ?? null) as Record<string, number> | null })));
  return new NextResponse(csv, { headers: { 'Content-Type': 'text/csv; charset=utf-8',
    'Content-Disposition': 'attachment; filename="koreksi_guru.csv"' } });
}
