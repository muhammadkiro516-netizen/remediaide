/**
 * Final-deck screenshots (butir 5). Playwright, 1920x1080 @2x, read-only on production except the student try-out
 * session (demo-session-coba, seeded for exactly that). Credentials come from .env.local (DEMO_TEACHER_EMAIL /
 * DEMO_TEACHER_PASSWORD) and are never printed; email/password fields and the teacher email are blurred in every shot.
 *
 *   npx tsx scripts/screenshots/capture.ts [--only 01,05] [--base https://remediaide.vercel.app]
 *     [--preview-base <url>]   (09_koreksi_guru: a deployment with NEXT_PUBLIC_FF_TEACHER_CORRECTION=1)
 * Output: ~/Desktop/FINAL_CAC/screenshots/NN_name.png (override with SHOTS_DIR).
 * 08 simulates an ML outage in THIS browser only (page.route answers 503 for /api/sessions/<id>/ml); the server is
 * untouched.
 */
import { existsSync, mkdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { chromium, type Browser, type Page } from '@playwright/test';

const arg = (k: string) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : undefined; };
if (existsSync('.env.local')) process.loadEnvFile('.env.local');
const BASE = arg('--base') ?? 'https://remediaide.vercel.app';
const PREVIEW = arg('--preview-base');
const ONLY = arg('--only')?.split(',');
const OUT = process.env.SHOTS_DIR ?? join(homedir(), 'Desktop', 'FINAL_CAC', 'screenshots');
const EMAIL = process.env.DEMO_TEACHER_EMAIL ?? '';
const PASSWORD = process.env.DEMO_TEACHER_PASSWORD ?? '';
const RESULTS = process.env.SHOT_SESSION_RESULTS ?? 'demo-session-hasil';
const TRY = process.env.SHOT_SESSION_TRY ?? 'demo-session-coba';
const SECRETS = [EMAIL, PASSWORD].filter(Boolean);

const scrub = (s: string) => SECRETS.reduce((t, x) => t.split(x).join('[disensor]'), s);
const want = (id: string) => !ONLY || ONLY.includes(id.slice(0, 2));

const BLUR_CSS = `#email, #password, input[type=email], input[type=password], input[name=email], input[name=password],
  [data-blur] { filter: blur(9px) !important; }`;

async function blur(page: Page) {
  await page.addStyleTag({ content: BLUR_CSS }).catch(() => {});
  if (!EMAIL) return;
  await page.evaluate((email) => {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const hits: HTMLElement[] = [];
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (n.textContent?.includes(email) && n.parentElement) hits.push(n.parentElement);
    }
    hits.forEach((el) => el.setAttribute('data-blur', '1'));
  }, EMAIL);
}

async function snap(page: Page, name: string) {
  await page.evaluate(() => window.scrollTo({ left: 0, top: window.scrollY, behavior: 'instant' }));
  await blur(page);
  await page.waitForTimeout(500);
  const path = join(OUT, `${name}.png`);
  await page.screenshot({ path });
  console.log('saved', path);
}

async function newPage(browser: Browser) {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, locale: 'id-ID' });
  return ctx.newPage();
}

async function login(page: Page, base: string) {
  if (!EMAIL || !PASSWORD) throw new Error('DEMO_TEACHER_EMAIL / DEMO_TEACHER_PASSWORD tidak ada di .env.local');
  await page.goto(`${base}/login`);
  await page.addStyleTag({ content: BLUR_CSS });
  await page.locator('#email').fill(EMAIL);
  await page.locator('#password').fill(PASSWORD);
  await page.locator('form button[type="submit"]').click();
  try {
    await page.waitForURL('**/dashboard**', { timeout: 30_000 });
  } catch {
    const msg = await page.locator('[role="alert"], .text-red-600, .text-red-700').allInnerTexts().catch(() => []);
    if (process.env.SHOT_DEBUG) { await blur(page); await page.screenshot({ path: process.env.SHOT_DEBUG }); }
    throw new Error(`login gagal: ${scrub(msg.join(' | ').slice(0, 200)) || 'tanpa pesan'} (url ${new URL(page.url()).pathname})`);
  }
}

async function openModeAi(page: Page, base: string) {
  await page.goto(`${base}/dashboard/sessions/${RESULTS}/results`);
  await page.waitForLoadState('networkidle');
  await page.getByRole('button', { name: /^Mode AI/ }).click();
}

async function teacherShots(browser: Browser) {
  const page = await newPage(browser);
  await login(page, BASE);

  if (want('02')) {
    await page.goto(`${BASE}/dashboard/sessions`);
    await page.waitForLoadState('networkidle');
    await page.getByRole('button', { name: /Buat Sesi/ }).first().click();
    const sel = page.locator('#session-test');
    await sel.waitFor();
    const opts = await sel.locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value).filter(Boolean));
    if (opts[0]) await sel.selectOption(opts[0]);
    await snap(page, '02_guru_buat_sesi'); // the form is never submitted
  }
  if (want('05')) {
    await page.goto(`${BASE}/dashboard/sessions/${RESULTS}/results`);
    await page.waitForLoadState('networkidle');
    await page.waitForTimeout(1500);
    await snap(page, '05_guru_dashboard_kelas');
  }
  if (want('06') || want('07')) {
    await openModeAi(page, BASE);
    const queue = page.getByRole('region', { name: 'Perlu dicek guru' });
    await queue.waitFor({ timeout: 30_000 });
    if (want('07')) {
      await queue.evaluate((el) => el.scrollIntoView({ block: 'start' }));
      await page.mouse.wheel(0, -90);
      await snap(page, '07_status_ditunda_perlu_dicek_guru');
    }
    if (want('06')) {
      const per = page.getByRole('region', { name: 'Diagnosis AI per siswa' });
      // a student the model labels Miskonsepsi, with the named misconception next to the question
      const badge = per.getByText(/^AI: Miskonsepsi/).first();
      await badge.evaluate((el) => {
        el.scrollIntoView({ block: 'start' });
        window.scrollBy(0, -110);
        const card = el.closest('li, article, section, div.rounded-lg, div.rounded-xl, div.rounded-md, div.border') as HTMLElement | null;
        if (card) { card.style.outline = '3px solid #f59e0b'; card.style.outlineOffset = '4px'; }
      });
      await snap(page, '06_guru_detail_siswa_dan_alasan_model');
    }
  }
  if (want('08')) {
    const p8 = await newPage(browser);
    await p8.context().addCookies(await page.context().cookies());
    await p8.route(/\/api\/sessions\/[^/]+\/ml(\?.*)?$/, (r) => r.fulfill({ status: 503, contentType: 'application/json',
      body: JSON.stringify({ success: false, error: { code: 'ML_UNAVAILABLE', message: 'Layanan AI sedang tidak tersedia. Hasil aturan v1 tetap dipakai.' } }) }));
    await openModeAi(p8, BASE);
    await p8.getByText(/Layanan AI server tidak tersedia/).waitFor({ timeout: 30_000 });
    await p8.evaluate(() => window.scrollTo({ top: 0 }));
    await snap(p8, '08_fallback_v1_kalau_model_gagal');
  }

  let pin: string | undefined;
  if (want('03') || want('04')) {
    const r = await page.request.get(`${BASE}/api/sessions`);
    const j = await r.json();
    const list = (j.data?.sessions ?? j.data ?? []) as { id: string; pinCode: string; state?: string }[];
    pin = list.find((s) => s.id === TRY)?.pinCode;
    if (!pin) throw new Error(`PIN sesi ${TRY} tidak ditemukan`);
  }
  return pin;
}

async function studentShots(browser: Browser, pin: string) {
  const page = await newPage(browser);
  await page.goto(`${BASE}/student/join`);
  await page.getByPlaceholder('· · · · · ·').fill(pin);
  await page.getByRole('button', { name: /gabung|join|masuk|lanjut/i }).first().click();
  const radios = page.locator('input[name="studentId"]');
  await radios.first().waitFor({ timeout: 20_000 });
  // --student N (0-based; default last) so repeated runs do not reuse a student who already answered
  const labels = page.locator('label:has(input[name="studentId"])');
  const k = arg('--student');
  await (k !== undefined ? labels.nth(Number(k)) : labels.last()).click();
  await page.locator('form button[type="submit"]').last().click();
  await page.waitForURL('**/student/quiz/**', { timeout: 30_000 });
  let first = true;
  for (let i = 0; i < 40; i++) {
    const opt = page.locator('label:has(input[name="quizAnswer"])');
    if (!(await opt.first().isVisible().catch(() => false))) {
      await page.waitForTimeout(1500);
      if (page.url().includes('/complete')) break;
      if (!(await opt.first().isVisible().catch(() => false))) break;
    }
    await opt.nth(i % 2).click();
    await page.locator(`[aria-label^="Nilai ${i % 2 ? 3 : 4}"]`).first().click();
    if (first && want('03')) {
      await page.locator('textarea').first().fill('Bagian yang diarsir ada 3 dari 8 bagian yang sama besar.').catch(() => {});
      await page.waitForTimeout(1200);
      await page.evaluate(() => { (document.body.style as CSSStyleDeclaration & { zoom: string }).zoom = '0.8'; window.scrollTo({ top: 0 }); });
      await snap(page, '03_siswa_soal_dengan_keyakinan');
      await page.evaluate(() => { (document.body.style as CSSStyleDeclaration & { zoom: string }).zoom = ''; });
      first = false;
    }
    if (!want('04')) return;
    const next = page.getByRole('button', { name: /Lanjut|Selesai/ }).last();
    for (let t = 0; t < 40 && !(await next.isEnabled()); t++) await page.waitForTimeout(500);
    const done = /Selesai/.test((await next.textContent()) ?? '');
    await next.click();
    if (done) {
      const confirm = page.getByRole('button', { name: /Ya|Kirim|Selesai/ }).last();
      if (await confirm.isVisible({ timeout: 2_000 }).catch(() => false)) await confirm.click();
      break;
    }
    await page.waitForTimeout(600);
  }
  await page.waitForURL('**/complete**', { timeout: 30_000 }).catch(() => {});
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(1500);
  if (want('04')) await snap(page, '04_siswa_hasil');
}

async function correctionShot(browser: Browser, base: string) {
  const page = await newPage(browser);
  await login(page, base);
  await openModeAi(page, base);
  const btn = page.getByRole('button', { name: 'Koreksi label' }).first();
  await btn.waitFor({ timeout: 30_000 });
  await btn.click();
  const group = page.getByRole('group', { name: 'Koreksi label' }).first();
  await group.getByLabel('Label yang benar').selectOption('MISKONSEPSI');
  await group.getByLabel('Catatan (opsional)').fill('Alasannya menunjukkan pecahan dijumlah pembilang dan penyebut.');
  const summary = page.getByTestId('correction-summary');
  await group.evaluate((el) => el.scrollIntoView({ block: 'center' }));
  await snap(page, '09_koreksi_guru');
  if (await summary.isVisible().catch(() => false)) {
    await summary.evaluate((el) => el.scrollIntoView({ block: 'center' }));
    await snap(page, '09b_koreksi_guru_ringkasan');
  }
}

async function main() {
  mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    if (want('01')) {
      const page = await newPage(browser);
      await page.goto(BASE);
      await page.waitForLoadState('networkidle');
      await snap(page, '01_landing');
    }
    // --pin: the public try-out PIN shown on the landing page (student shots without a teacher login)
    const teacher = ['02', '05', '06', '07', '08'].some(want) || (!arg('--pin') && ['03', '04'].some(want));
    const pin = arg('--pin') ?? (teacher ? await teacherShots(browser) : undefined);
    if (arg('--pin') && teacher) await teacherShots(browser);
    if (pin) await studentShots(browser, pin);
    if (want('09')) {
      if (!PREVIEW) console.log('09 dilewati: --preview-base tidak diberikan');
      else await correctionShot(browser, PREVIEW);
    }
  } finally {
    await browser.close();
  }
}

main().catch((e) => { console.error(scrub(String(e?.stack ?? e))); process.exit(1); });
