import { describe, expect, it, vi } from 'vitest';
import { NextRequest } from 'next/server';

vi.mock('@/lib/auth/session', () => ({ requireTeacherSession: vi.fn(() => { throw new Error('must not be called'); }) }));
vi.mock('@/lib/db/client', () => ({ prisma: {} }));

describe('teacher-corrections API with the flag OFF (production default)', () => {
  it('answers 404 to POST, GET and export without touching auth or the database', async () => {
    delete process.env.NEXT_PUBLIC_FF_TEACHER_CORRECTION;
    const { POST, GET } = await import('./route');
    const exp = await import('./export/route');
    expect((await POST(new NextRequest('http://x/api/teacher-corrections', { method: 'POST', body: '{}' }))).status).toBe(404);
    expect((await GET(new NextRequest('http://x/api/teacher-corrections?sessionId=s'))).status).toBe(404);
    expect((await exp.GET(new NextRequest('http://x/api/teacher-corrections/export?sessionId=s'))).status).toBe(404);
  });
});
