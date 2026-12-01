/**
 * One-off DB operations for the final (1 Dec 2026), run INSIDE a Vercel Preview build because DATABASE_URL is a
 * Vercel secret that cannot be pulled locally. Note: the Neon integration gives every Preview deployment its own Neon
 * branch, so a Preview run only changes that branch; the production DB needs one Production run (done at the v2.0 merge).
 * No-op unless FINAL_DB_OPS=1 and VERCEL_ENV is preview or production. Prints counts only, never connection strings.
 *   1. D-36 migration 20261130000000_teacher_corrections, idempotent (IF NOT EXISTS), recorded in _prisma_migrations
 *      when that table exists. Rollback: prisma/migrations/20261130000000_teacher_corrections/down.sql.
 *   2. Student try-out session demo-session-coba: ACTIVE with started_at = NULL, so the deadline check
 *      (startedAt + durationSeconds, server and client) no longer expires it during the final.
 */
import { createHash, randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { PrismaClient } from '@prisma/client';

if (process.env.FINAL_DB_OPS !== '1' || !['preview', 'production'].includes(process.env.VERCEL_ENV ?? '')) process.exit(0);
console.log(`[final-db-ops] lingkungan: ${process.env.VERCEL_ENV}`);

const NAME = '20261130000000_teacher_corrections';
const sqlFile = readFileSync(new URL(`../../prisma/migrations/${NAME}/migration.sql`, import.meta.url), 'utf8');
const checksum = createHash('sha256').update(sqlFile).digest('hex');

const STEPS = [
  `CREATE TABLE IF NOT EXISTS "teacher_corrections" (
    "id" TEXT NOT NULL, "school_id" TEXT NOT NULL, "session_pin_id" TEXT NOT NULL, "teacher_id" TEXT NOT NULL,
    "student_id" TEXT NOT NULL, "kc_id" TEXT NOT NULL, "model_label" TEXT NOT NULL, "teacher_label" TEXT NOT NULL,
    "model_conf" DOUBLE PRECISION NOT NULL, "model_probs" JSONB, "deferred" BOOLEAN NOT NULL DEFAULT false, "note" TEXT,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "teacher_corrections_pkey" PRIMARY KEY ("id"))`,
  `CREATE INDEX IF NOT EXISTS "teacher_corrections_school_id_idx" ON "teacher_corrections"("school_id")`,
  `CREATE UNIQUE INDEX IF NOT EXISTS "teacher_corrections_session_pin_id_student_id_kc_id_teacher_key"
    ON "teacher_corrections"("session_pin_id", "student_id", "kc_id", "teacher_id")`,
  ...[['session_pin_id', 'session_pins'], ['teacher_id', 'teachers'], ['student_id', 'students']].map(([col, ref]) =>
    `DO $$ BEGIN
       IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'teacher_corrections_${col}_fkey') THEN
         ALTER TABLE "teacher_corrections" ADD CONSTRAINT "teacher_corrections_${col}_fkey" FOREIGN KEY ("${col}")
           REFERENCES "${ref}"("id") ON DELETE CASCADE ON UPDATE CASCADE;
       END IF; END $$`),
];

const prisma = new PrismaClient();
try {
  const before = await prisma.$queryRawUnsafe(`SELECT to_regclass('public.teacher_corrections') IS NOT NULL AS ok`);
  await prisma.$transaction(async (tx) => {
    for (const s of STEPS) await tx.$executeRawUnsafe(s);
    const [{ has }] = await tx.$queryRawUnsafe(`SELECT to_regclass('public._prisma_migrations') IS NOT NULL AS has`);
    if (has) {
      const n = await tx.$executeRawUnsafe(
        `INSERT INTO "_prisma_migrations" (id, checksum, finished_at, migration_name, started_at, applied_steps_count)
         SELECT $1, $2, now(), $3, now(), 1 WHERE NOT EXISTS (SELECT 1 FROM "_prisma_migrations" WHERE migration_name = $3)`,
        randomUUID(), checksum, NAME);
      console.log(`[final-db-ops] _prisma_migrations: ${n ? 'dicatat' : 'sudah ada'}`);
    } else console.log('[final-db-ops] _prisma_migrations: tabel tidak ada (lewati pencatatan)');
    const u = await tx.$executeRawUnsafe(
      `UPDATE "session_pins" SET "state" = 'ACTIVE', "started_at" = NULL, "closed_at" = NULL WHERE "id" = 'demo-session-coba'`);
    console.log(`[final-db-ops] demo-session-coba diperbarui: ${u}`);
  });
  const [{ n }] = await prisma.$queryRawUnsafe(`SELECT count(*)::int AS n FROM "teacher_corrections"`);
  console.log(`[final-db-ops] teacher_corrections: ${before[0].ok ? 'sudah ada' : 'dibuat'}, ${n} baris`);
} catch (e) {
  console.error('[final-db-ops] GAGAL:', e?.code ?? '', String(e?.message ?? e).split('\n')[0].replace(/postgres(ql)?:\/\/\S+/g, '***'));
  process.exit(1);
} finally {
  await prisma.$disconnect();
}
