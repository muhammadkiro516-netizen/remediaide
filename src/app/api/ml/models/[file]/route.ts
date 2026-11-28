/**
 * GET /api/ml/models/:file — on-device Layer 1 model files (LightGBM ONNX, T68) for the teacher's browser.
 * These weights are derived from Eedi data (CC BY-NC-ND), so they are no longer in public/ (D-29): the bytes come from
 * the private model store (edge-models.ts) and are only served to a logged-in teacher (judge accounts included).
 */
import { NextRequest, NextResponse } from 'next/server';
import { requireTeacherSession } from '@/lib/auth/session';
import { privateModelBytes } from '@/lib/ml/edge-models';

export const runtime = 'nodejs';
const ALLOWED = new Set(['l1_b4.onnx', 'l1_bbin.onnx']);

export async function GET(_request: NextRequest, context: { params: { file: string } }) {
  try {
    await requireTeacherSession();
  } catch (err) {
    if (err instanceof NextResponse) return err;
    throw err;
  }
  const { file } = context.params;
  if (!ALLOWED.has(file)) {
    return NextResponse.json({ success: false, error: { code: 'NOT_FOUND', message: 'Model tidak ditemukan.' } }, { status: 404 });
  }
  try {
    const bytes = await privateModelBytes(file);
    return new NextResponse(Buffer.from(bytes), {
      headers: { 'Content-Type': 'application/octet-stream', 'Cache-Control': 'private, max-age=3600' },
    });
  } catch (err) {
    console.warn('[ml-models] unavailable:', err instanceof Error ? err.message : err);
    return NextResponse.json({ success: false, error: { code: 'UNAVAILABLE', message: 'Model perangkat belum tersedia.' } }, { status: 503 });
  }
}
