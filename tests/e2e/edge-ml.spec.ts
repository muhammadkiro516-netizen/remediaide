/**
 * D-29: three layers live without a paid server. One flow: students answer the pilot instrument (Indonesian reasons on
 * the key questions) → teacher generates groups → Mode AI shows the edge model (CO-KT ONNX + bilingual TF-IDF + L3):
 * model version, conformal sets, the "Perlu dicek guru" queue and Indonesian misconception names.
 * Needs a session prepared with scripts/seed-pilot-instrument.ts (PILOT_DUMMY_STUDENTS, PILOT_PIN, PILOT_ACTIVE=1).
 *   PLAYWRIGHT_BASE_URL=... E2E_PIN=... E2E_SESSION_ID=... E2E_TEACHER_EMAIL=... E2E_TEACHER_PASSWORD=... \
 *   E2E_STUDENTS=3 npx playwright test -c playwright.ml.config.ts edge-ml
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test, type Page } from '@playwright/test';

// Functional check only: realistic Indonesian reasons per key question from MAP-ID (these texts are in the training data,
// so this proves the wiring end to end, not accuracy).
const KEY: Record<string, { option: string; reason: string; expected_misconception: string }> =
  JSON.parse(readFileSync(join(__dirname, 'fixtures/edge_reasons.json'), 'utf8')).items;

const PIN = process.env.E2E_PIN ?? '';
const SESSION = process.env.E2E_SESSION_ID ?? '';
const EMAIL = process.env.E2E_TEACHER_EMAIL ?? '';
const PASSWORD = process.env.E2E_TEACHER_PASSWORD ?? '';
const N_STUDENTS = Number(process.env.E2E_STUDENTS ?? 3);
const OFFSET = Number(process.env.E2E_STUDENT_OFFSET ?? 0); // skip students who already answered
const WAIT_MS = Number(process.env.E2E_READ_MS ?? 7000); // stay above tau_min so answers are not "rapid guesses"
const REASONS = [
  'karena penyebutnya lebih besar jadi pecahannya juga lebih besar',
  'aku menjumlahkan pembilang dengan pembilang dan penyebut dengan penyebut',
  'karena 3 dari 9 bagian tidak diarsir jadi sepertiganya',
  'angka yang lebih panjang nilainya lebih besar',
  'aku kalikan dulu baru bagi supaya hasilnya benar',
];

test.describe.configure({ mode: 'serial' });

async function answerAll(page: Page, s: number) {
  for (let q = 0; q < 40; q++) {
    if (page.url().includes('/complete')) return q;
    await page.getByRole('group', { name: 'Pilihan jawaban' }).or(page.locator('fieldset[aria-label="Pilihan jawaban"]')).waitFor({ timeout: 30_000 });
    const opts = page.locator('input[name="quizAnswer"]');
    const n = await opts.count();
    const key = KEY[String(q + 1)];
    const pick = key && s % 2 === 0 ? opts.and(page.locator(`[value="${key.option}"]`)) : opts.nth((s + q) % n);
    await pick.locator('xpath=..').click();
    await page.getByRole('button', { name: new RegExp(`^Nilai ${(s * 2 + q) % 6}:`) }).click();
    const box = page.locator('textarea#explanation');
    if (await box.isVisible()) await box.fill(key && s % 2 === 0 ? key.reason : REASONS[(s + q) % REASONS.length]);
    await page.waitForTimeout(WAIT_MS);
    const before = page.url();
    await page.locator('div.fixed.bottom-0 button').click();
    await page.waitForFunction(([u, k]) => location.href !== u || !document.querySelector(`[aria-label^="Soal ${k} dari"]`),
      [before, q + 1] as const, { timeout: 30_000 }).catch(() => {});
    await page.waitForTimeout(500);
  }
  return -1;
}

test('students answer the pilot items with Indonesian reasons', async ({ browser }) => {
  test.skip(!PIN, 'E2E_PIN not set');
  test.setTimeout(N_STUDENTS * 420_000);
  for (let s = OFFSET; s < OFFSET + N_STUDENTS; s++) {
    const ctx = await browser.newContext();
    const page = await ctx.newPage();
    await page.goto('/student/join');
    await page.locator('input[inputmode=numeric]').first().fill(PIN);
    await page.locator('form button[type=submit]').first().click();
    const radios = page.locator('input[name=studentId]');
    await radios.first().waitFor({ timeout: 20_000 });
    const avail = await radios.count();
    console.log(`[edge-e2e] roster ${avail}`);
    await radios.nth(Math.min(s - OFFSET, avail - 1)).locator('xpath=..').click();
    await page.locator('form button[type=submit]').first().click();
    await page.waitForURL('**/student/quiz/**', { timeout: 30_000 });
    await answerAll(page, s);
    await expect(page).toHaveURL(/complete/, { timeout: 30_000 });
    await ctx.close();
  }
});

test('teacher sees three live layers from the edge pipeline', async ({ page }) => {
  test.skip(!SESSION || !PASSWORD, 'E2E_SESSION_ID / E2E_TEACHER_PASSWORD not set');
  test.setTimeout(180_000);
  await page.goto('/login');
  await page.locator('#email').fill(EMAIL);
  await page.locator('#password').fill(PASSWORD);
  await page.locator('form button[type="submit"]').click();
  await page.waitForURL('**/dashboard**', { timeout: 30_000 });
  const lat: number[] = [];
  for (let i = 0; i < Number(process.env.E2E_REPEAT ?? 1); i++) {
    const t0 = Date.now();
    const res = await page.request.post(`/api/sessions/${SESSION}/groups`, { data: { action: 'generate' }, timeout: 90_000 });
    lat.push(Date.now() - t0);
    expect(res.status()).toBe(200);
  }
  console.log(`[edge-e2e] generate latency ms: ${JSON.stringify(lat)}`);
  const ml = await (await page.request.get(`/api/sessions/${SESSION}/ml`)).json();
  expect(ml.data.available).toBe(true);
  expect(ml.data.modelVersion).toBe('rmd2-edge-cokt5onnx+l2-tfidf-bi');
  console.log(`[edge-e2e] students ${ml.data.students.length}, queue ${ml.data.queue.length}, groups ${JSON.stringify(ml.data.groups)}`);
  const named = ml.data.students.flatMap((s: { perQuestion: { misconceptionLabel: string | null }[] }) =>
    s.perQuestion.map((q) => q.misconceptionLabel).filter(Boolean));
  console.log(`[edge-e2e] named misconceptions: ${JSON.stringify(named)}`);
  const sets = ml.data.students.flatMap((s: { perQuestion: { predictionSet: string[] }[] }) => s.perQuestion.map((q) => q.predictionSet.length));
  console.log(`[edge-e2e] conformal set sizes: ${JSON.stringify(sets)}`);
  await page.goto(`/dashboard/sessions/${SESSION}/results`);
  await page.getByRole('button', { name: /^Mode AI/ }).click();
  await expect(page.getByTestId('ml-model-version')).toHaveText('rmd2-edge-cokt5onnx+l2-tfidf-bi', { timeout: 30_000 });
  await expect(page.getByTestId('ml-edge-note')).toBeVisible();
  await expect(page.getByRole('heading', { name: /Perlu dicek guru/ })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Diagnosis AI per siswa' })).toBeVisible();
  await page.screenshot({ path: 'test-results/edge-ml.png', fullPage: true });
  await page.getByLabel('Utamakan menangkap miskonsepsi').check();
  await expect(page.getByTestId('ml-model-version')).toBeVisible();
  await page.screenshot({ path: 'test-results/edge-ml-priority.png', fullPage: true });
});
