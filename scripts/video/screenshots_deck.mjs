// Six 1920×1080 production screenshots for the pitch deck. node scripts/video/screenshots_deck.mjs <outdir>
// Env: REC_PIN + REC_STUDENT_IDX (unused student in the test teacher's recording class) for the student flow.
import { chromium } from '@playwright/test';
import { mkdirSync, readFileSync } from 'fs';
import { homedir } from 'os';
const BASE = 'https://remediaide.vercel.app';
const OUT = process.argv[2]; mkdirSync(OUT, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch({ channel: 'chrome' });
const desk = () => b.newContext({ viewport: { width: 1440, height: 810 }, deviceScaleFactor: 4 / 3, locale: 'id-ID' });

// 1 landing
{ const c = await desk(); const p = await c.newPage();
  await p.goto(BASE + '/', { waitUntil: 'networkidle' }); await sleep(800);
  await p.screenshot({ path: `${OUT}/01_landing.png` }); await c.close(); }

// 2 student flow (phone viewport), key question with reason typed
{ const c = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, locale: 'id-ID' }); const p = await c.newPage();
  await p.goto(BASE + '/student/join', { waitUntil: 'networkidle' });
  await p.locator('input[inputmode=numeric]').first().fill(process.env.REC_PIN);
  await p.locator('form button[type=submit]').first().click();
  const r = p.locator('input[name=studentId]'); await r.first().waitFor({ timeout: 20000 });
  await r.nth(Number(process.env.REC_STUDENT_IDX ?? 0)).locator('xpath=..').click();
  await p.locator('form button[type=submit]').first().click();
  await p.waitForURL('**/student/quiz/**', { timeout: 30000 }); await p.waitForLoadState('networkidle');
  // q1 quickly, then q2 (1/2 ÷ 6) with a reason
  await p.locator('input[name="quizAnswer"]').first().waitFor(); await sleep(6500);
  await p.locator('input[name="quizAnswer"]').first().locator('xpath=..').click();
  await p.getByRole('button', { name: /^Nilai 4:/ }).click(); await p.locator('div.fixed.bottom-0 button').click();
  await p.locator('textarea#explanation').waitFor({ timeout: 20000 }); await sleep(800);
  await p.locator('input[name="quizAnswer"]').and(p.locator('[value="C"]')).locator('xpath=..').click();
  await p.getByRole('button', { name: /^Nilai 5:/ }).click();
  await p.locator('textarea#explanation').fill('karena setengah dikali 6 hasilnya 3');
  await p.locator('textarea#explanation').scrollIntoViewIfNeeded(); await sleep(600);
  await p.screenshot({ path: `${OUT}/_02_siswa_hp_raw.png` }); await c.close(); }

// 3–6 judge view of the demo class (synthetic data)
{ const [e, pw] = readFileSync(`${homedir()}/Desktop/RAHASIA_password_juri.txt`, 'utf8').split('\n').map((s) => s.trim());
  const c = await desk(); const p = await c.newPage();
  await p.goto(BASE + '/login'); await p.locator('#email').fill(e); await p.locator('#password').fill(pw);
  await p.locator('form button[type="submit"]').click(); await p.waitForURL('**/dashboard**', { timeout: 30000 });
  await p.goto(BASE + '/dashboard/sessions/demo-session-hasil/results', { waitUntil: 'networkidle' }); await sleep(1200);
  await p.screenshot({ path: `${OUT}/03_dasbor_kelas_demo.png` });
  await p.getByRole('button', { name: /^Mode AI/ }).click();
  await p.getByRole('heading', { name: /Perlu dicek guru/ }).waitFor({ timeout: 30000 }); await sleep(1000);
  await p.getByRole('heading', { name: /Perlu dicek guru/ }).scrollIntoViewIfNeeded(); await p.mouse.wheel(0, -260); await sleep(800);
  await p.screenshot({ path: `${OUT}/04_perlu_dicek_guru.png` });
  const card = p.locator('section[aria-label="Diagnosis AI per siswa"] div.rounded-lg').filter({ has: p.getByText('DEMO-11', { exact: true }) }).first();
  await card.scrollIntoViewIfNeeded(); await p.mouse.wheel(0, 260); await sleep(800);
  await p.screenshot({ path: `${OUT}/05_detail_siswa_miskonsepsi_conformal.png` });
  await p.getByLabel('Utamakan menangkap miskonsepsi').check(); await sleep(2500);
  await p.getByLabel('Utamakan menangkap miskonsepsi').scrollIntoViewIfNeeded(); await p.mouse.wheel(0, -120); await sleep(800);
  await p.screenshot({ path: `${OUT}/06_toggle_prioritas_aktif.png` }); await c.close(); }
await b.close();
console.log('ok');
