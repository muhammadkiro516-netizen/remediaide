/**
 * D-36 "Koreksi label" end to end (preview / local only: needs NEXT_PUBLIC_FF_TEACHER_CORRECTION=1 at build time and a
 * teacher who owns a session with stored ML results, e.g. the demo class from scripts/seed-demo-judge.ts on a server
 * WITHOUT JUDGE_EMAILS). Credentials come from the environment and are never printed.
 *   PLAYWRIGHT_BASE_URL=... E2E_TEACHER_EMAIL=... E2E_TEACHER_PASSWORD=... npx playwright test -c playwright.ml.config.ts teacher-correction
 */
import { expect, test } from '@playwright/test';

const EMAIL = process.env.E2E_TEACHER_EMAIL ?? 'juri@remediaide.id';
const PASSWORD = process.env.E2E_TEACHER_PASSWORD ?? '';
const SESSION = process.env.E2E_SESSION_ID ?? 'demo-session-hasil';

test('teacher corrects one AI label; summary and export reflect it', async ({ page }) => {
  test.skip(!PASSWORD, 'E2E_TEACHER_PASSWORD not set');
  test.setTimeout(120_000);
  await page.goto('/login');
  await page.locator('#email').fill(EMAIL);
  await page.locator('#password').fill(PASSWORD);
  await page.locator('form button[type="submit"]').click();
  await page.waitForURL('**/dashboard**', { timeout: 30_000 });
  await page.goto(`/dashboard/sessions/${SESSION}/results`);
  await page.getByRole('button', { name: /^Mode AI/ }).click();
  const perStudent = page.getByRole('region', { name: 'Diagnosis AI per siswa' });
  await expect(perStudent).toBeVisible({ timeout: 30_000 });
  await perStudent.getByRole('button', { name: /^(Koreksi label|Ubah koreksi)$/ }).first().click();
  await page.getByLabel('Label yang benar').selectOption('MISKONSEPSI');
  await page.getByLabel('Catatan (opsional)').fill('uji e2e: alasan menunjukkan salah konsep');
  await page.getByRole('button', { name: 'Simpan' }).click();
  await expect(perStudent.getByTestId('correction-current').first()).toHaveText('guru: Miskonsepsi');
  await expect(page.getByTestId('correction-summary')).toContainText(/\d+ koreksi, \d+% setuju dengan model/);
  const csv = await (await page.request.get(`/api/teacher-corrections/export?sessionId=${SESSION}`)).text();
  expect(csv.split('\n')[0]).toBe('id,teacher_id,student_id,kc_id,model_label,teacher_label,model_conf,deferred,note,created_at,p_P,p_L,p_M,p_T');
  expect(csv).toContain('MISKONSEPSI');
});
