/**
 * Rotate the read-only judge account password (juri@remediaide.id) in the database DATABASE_URL points to.
 * The new random password is written ONLY to ~/Desktop/RAHASIA_password_juri.txt (chmod 600); it is never printed.
 *
 *   npx tsx --env-file=.env scripts/rotate-judge-password.ts
 *
 * After running: copy the password from the file into the submission form; the old password stops working at once.
 */
import { PrismaClient } from '@prisma/client';
import bcrypt from 'bcryptjs';
import { randomBytes } from 'node:crypto';
import { chmodSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';

const EMAIL = process.env.JUDGE_EMAIL ?? 'juri@remediaide.id';

async function main() {
  const prisma = new PrismaClient();
  try {
    const judge = await prisma.teacher.findUnique({ where: { email: EMAIL }, select: { id: true } });
    if (!judge) throw new Error(`Akun ${EMAIL} tidak ditemukan.`);
    const pw = randomBytes(15).toString('base64').replace(/[+/=]/g, 'x');
    await prisma.teacher.update({ where: { id: judge.id }, data: { passwordHash: await bcrypt.hash(pw, 12) } });
    const file = `${homedir()}/Desktop/RAHASIA_password_juri.txt`;
    writeFileSync(file, `${EMAIL}\n${pw}\n(dirotasi ${new Date().toISOString()}; password lama tidak berlaku)\n`);
    chmodSync(file, 0o600);
    console.log(`Password ${EMAIL} diganti. Password baru ada di ${file} (tidak dicetak).`);
  } finally {
    await prisma.$disconnect();
  }
}

main().catch((e) => {
  console.error(e instanceof Error ? e.message : e);
  process.exit(1);
});
