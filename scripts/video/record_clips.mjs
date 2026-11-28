// B3: record the app screen clips for the demo video (Playwright, 1920×1080, visible cursor with click ripple).
//   node scripts/video/record_clips.mjs <outdir> [clip ...]
// Credentials are read from ~/Desktop/RAHASIA_password_*.txt and typed into password fields (rendered as dots);
// they are never printed. Env: BASE (default production), REC_PIN, REC_SESSION (test-teacher recording session).
import { chromium } from '@playwright/test';
import { mkdirSync, readFileSync, readdirSync, renameSync, writeFileSync } from 'fs';
import { homedir } from 'os';
import { join } from 'path';

const BASE = process.env.BASE ?? 'https://remediaide.vercel.app';
const OUT = process.argv[2];
const ONLY = process.argv.slice(3);
mkdirSync(OUT, { recursive: true });
const cred = (f) => { const [e, p] = readFileSync(`${homedir()}/Desktop/${f}`, 'utf8').split('\n').map((s) => s.trim()); return { e, p }; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const timings = {};
let T0 = Date.now();

const CURSOR = `
(() => {
  const add = () => {
    if (document.getElementById('__cur')) return;
    const c = document.createElement('div'); c.id = '__cur';
    c.style.cssText = 'position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;' +
      'background:rgba(37,99,235,.35);border:2px solid #1d4ed8;z-index:2147483647;pointer-events:none;transition:transform .08s';
    document.documentElement.appendChild(c);
    addEventListener('mousemove', (e) => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
    addEventListener('mousedown', (e) => {
      c.style.transform = 'scale(.7)';
      const r = document.createElement('div');
      r.style.cssText = 'position:fixed;left:' + e.clientX + 'px;top:' + e.clientY + 'px;width:10px;height:10px;margin:-5px 0 0 -5px;' +
        'border-radius:50%;border:3px solid #2563eb;z-index:2147483646;pointer-events:none;transition:all .45s ease-out;opacity:1';
      document.documentElement.appendChild(r);
      requestAnimationFrame(() => { r.style.width = r.style.height = '56px'; r.style.margin = '-28px 0 0 -28px'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 600);
    }, true);
    addEventListener('mouseup', () => { c.style.transform = 'scale(1)'; }, true);
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', add); else add();
})();`;

let mouse = { x: 960, y: 540 };
async function moveTo(page, loc, opts = {}) {
  await loc.scrollIntoViewIfNeeded();
  await sleep(250);
  const b = await loc.boundingBox();
  if (!b) return;
  const x = b.x + b.width / 2, y = b.y + b.height / 2;
  await page.mouse.move(x, y, { steps: opts.steps ?? 25 });
  mouse = { x, y };
  await sleep(opts.pause ?? 350);
}
async function click(page, loc, opts) { await moveTo(page, loc, opts); await page.mouse.down(); await sleep(90); await page.mouse.up(); }
async function typeSlow(page, loc, text, delay = 70) { await click(page, loc); await loc.pressSequentially(text, { delay }); }
async function scrollSlow(page, dy, steps = 40, pause = 25) {
  for (let i = 0; i < steps; i++) { await page.mouse.wheel(0, dy / steps); await sleep(pause); }
}
async function label(page, text) {
  await page.evaluate((t) => {
    let d = document.getElementById('__lbl');
    if (!d) { d = document.createElement('div'); d.id = '__lbl'; document.documentElement.appendChild(d); }
    d.textContent = t;
    d.style.cssText = 'position:fixed;right:24px;top:24px;z-index:2147483645;background:#0f172a;color:#fff;font:600 18px Inter,system-ui,sans-serif;' +
      'padding:8px 14px;border-radius:10px;opacity:.92';
  }, text);
}
async function highlight(page, loc, text) {
  await loc.scrollIntoViewIfNeeded();
  const b = await loc.boundingBox();
  if (!b) return;
  await page.evaluate(({ b, text }) => {
    const d = document.createElement('div'); d.className = '__hl';
    d.style.cssText = `position:absolute;left:${b.x + scrollX - 8}px;top:${b.y + scrollY - 6}px;width:${b.width + 16}px;height:${b.height + 12}px;` +
      'border:3px solid #f59e0b;border-radius:10px;z-index:2147483640;pointer-events:none;box-shadow:0 0 0 9999px rgba(15,23,42,.18)';
    if (text) { const t = document.createElement('div'); t.textContent = text;
      const side = b.x + b.width / 2 > innerWidth / 2 ? 'right:0' : 'left:0';
      t.style.cssText = 'position:absolute;' + side + ';top:-34px;background:#f59e0b;color:#111;font:700 16px Inter,system-ui,sans-serif;padding:4px 10px;border-radius:8px;white-space:nowrap';
      d.appendChild(t); }
    document.body.appendChild(d);
  }, { b, text });
}
const clearHl = (page) => page.evaluate(() => document.querySelectorAll('.__hl').forEach((e) => e.remove()));

async function clip(name, fn, { mobile = false } = {}) {
  if (ONLY.length && !ONLY.includes(name)) return;
  const b = await chromium.launch({ channel: 'chrome' });
  // desktop: 1440×810 CSS px at 4/3 device pixels = crisp 1920×1080 frames with larger, readable text
  const vp = mobile ? { width: 390, height: 844 } : { width: 1440, height: 810 };
  const dir = join(OUT, '_tmp_' + name); mkdirSync(dir, { recursive: true });
  const ctx = await b.newContext({ viewport: vp, deviceScaleFactor: mobile ? 2 : 4 / 3,
    recordVideo: { dir, size: mobile ? { width: 780, height: 1688 } : { width: 1920, height: 1080 } },
    locale: 'id-ID', colorScheme: 'light', ...(mobile ? { isMobile: false, hasTouch: false } : {}) });
  await ctx.addInitScript(CURSOR);
  const page = await ctx.newPage();
  T0 = Date.now();
  mouse = { x: vp.width / 2, y: vp.height / 2 };
  try { await fn(page, ctx); } catch (e) { console.error(name, 'ERROR', e.message); }
  await sleep(800);
  await ctx.close(); await b.close();
  const f = readdirSync(dir).find((x) => x.endsWith('.webm'));
  if (f) renameSync(join(dir, f), join(OUT, `${name}.webm`));
  console.log('recorded', name);
}

async function loginAs(page, file) {
  const c = cred(file);
  await page.goto(BASE + '/login', { waitUntil: 'networkidle' });
  await sleep(1200);
  await typeSlow(page, page.locator('#email'), c.e, 45);
  await typeSlow(page, page.locator('#password'), c.p, 35);
  await sleep(500);
  await click(page, page.locator('form button[type="submit"]'));
  await page.waitForURL('**/dashboard**', { timeout: 30000 });
  await page.waitForLoadState('networkidle');
  await sleep(1500);
}

// ── clips ─────────────────────────────────────────────────────────────────────
await clip('c01_landing', async (page) => {
  await page.goto(BASE + '/', { waitUntil: 'networkidle' });
  await sleep(2500);
  await moveTo(page, page.getByText('45,1%').first(), { pause: 1200 });
  await moveTo(page, page.getByText('34,7%').first(), { pause: 1500 });
  await moveTo(page, page.getByRole('link', { name: /Coba sebagai juri/ }).nth(1), { pause: 1200 });
  await scrollSlow(page, 1100, 60, 30); await sleep(1500);
  await scrollSlow(page, 900, 60, 30); await sleep(2500);
});

await clip('c02_siswa', async (page) => {
  await page.goto(BASE + '/student/join', { waitUntil: 'networkidle' });
  await sleep(1500);
  await typeSlow(page, page.locator('input[inputmode=numeric]').first(), process.env.REC_PIN, 180);
  await sleep(600);
  await click(page, page.locator('form button[type=submit]').first());
  const r = page.locator('input[name=studentId]'); await r.first().waitFor({ timeout: 20000 }); await sleep(1500);
  await click(page, r.nth(Number(process.env.REC_STUDENT_IDX ?? 0)).locator('xpath=..')); await sleep(700);
  await click(page, page.locator('form button[type=submit]').first());
  await page.waitForURL('**/student/quiz/**', { timeout: 30000 }); await page.waitForLoadState('networkidle'); await sleep(2000);
  // q1 (no reason), q2 (key question 1/2 ÷ 6 with a misconception reason), q3
  const plan = [{ opt: 0, cri: 4 }, { opt: 'C', cri: 5, reason: 'karena setengah dikali 6 hasilnya 3' }, { opt: 1, cri: 2 }];
  for (const step of plan) {
    await page.locator('input[name="quizAnswer"]').first().waitFor({ timeout: 20000 }); await sleep(1500);
    const opts = page.locator('input[name="quizAnswer"]');
    const pick = typeof step.opt === 'number' ? opts.nth(step.opt) : opts.and(page.locator(`[value="${step.opt}"]`));
    await click(page, pick.locator('xpath=..')); await sleep(800);
    await click(page, page.getByRole('button', { name: new RegExp(`^Nilai ${step.cri}:`) })); await sleep(900);
    const box = page.locator('textarea#explanation');
    if (step.reason && await box.isVisible()) { await typeSlow(page, box, step.reason, 75); await sleep(1200); }
    await sleep(2500);
    await click(page, page.locator('div.fixed.bottom-0 button')); await sleep(1800);
  }
  await sleep(1000);
}, { mobile: true });

await clip('c03_login_juri', async (page) => {
  await loginAs(page, 'RAHASIA_password_juri.txt');
  await click(page, page.getByRole('link', { name: /^Sesi$/ }).first()).catch(() => {});
  await page.waitForLoadState('networkidle'); await sleep(2000);
  await page.goto(BASE + '/dashboard/sessions/demo-session-hasil/results', { waitUntil: 'networkidle' });
  await sleep(2500); await scrollSlow(page, 700, 50, 30); await sleep(2000);
});

await clip('c04_mode_ai', async (page) => {
  await loginAs(page, 'RAHASIA_password_juri.txt');
  await page.goto(BASE + '/dashboard/sessions/demo-session-hasil/results', { waitUntil: 'networkidle' }); await sleep(1500);
  await click(page, page.getByRole('button', { name: /^Mode AI/ }));
  await page.getByRole('heading', { name: /Perlu dicek guru/ }).waitFor({ timeout: 30000 }); await sleep(1500);
  await moveTo(page, page.getByTestId('ml-model-version'), { pause: 1500 });
  await scrollSlow(page, 380, 40, 30); await sleep(1200);
  const card = page.locator('section[aria-label="Perlu dicek guru"] > div > div').first();
  await highlight(page, card, 'Perlu dicek guru'); await sleep(2500); await clearHl(page);
  const ragu = card.getByText(/^ragu:/).first();
  await highlight(page, ragu, 'himpunan conformal: model ragu di antara beberapa kuadran'); await sleep(3000); await clearHl(page);
  const mis = page.locator('section[aria-label="Perlu dicek guru"] td.text-gray-700').filter({ hasText: /\w{6,}/ }).first();
  if (await mis.count()) { await highlight(page, mis, 'nama miskonsepsi dari alasan siswa'); await sleep(3000); await clearHl(page); }
  await sleep(1000);
});

await clip('c05_toggle', async (page) => {
  await loginAs(page, 'RAHASIA_password_juri.txt');
  await page.goto(BASE + '/dashboard/sessions/demo-session-hasil/results', { waitUntil: 'networkidle' }); await sleep(1000);
  await click(page, page.getByRole('button', { name: /^Mode AI/ }));
  await page.getByRole('heading', { name: /Perlu dicek guru/ }).waitFor({ timeout: 30000 }); await sleep(1200);
  const card = page.locator('div.rounded-lg').filter({ has: page.getByText('DEMO-32', { exact: true }) }).last();
  await card.scrollIntoViewIfNeeded(); await page.mouse.wheel(0, -200); await sleep(800);
  await highlight(page, card.locator('div').first(), 'sebelum: DEMO-32'); await sleep(2500); await clearHl(page);
  const t = page.getByLabel('Utamakan menangkap miskonsepsi');
  await t.scrollIntoViewIfNeeded(); await sleep(800);
  await click(page, t, { pause: 900 }); await sleep(2500);
  await card.scrollIntoViewIfNeeded(); await page.mouse.wheel(0, -200); await sleep(800);
  await highlight(page, card.locator('div').first(), 'sesudah: Miskonsepsi diutamakan'); await sleep(3500); await clearHl(page);
});

await clip('c06_budi', async (page) => {
  await loginAs(page, 'RAHASIA_password_juri.txt');
  await page.goto(BASE + '/dashboard/sessions/demo-session-hasil/results', { waitUntil: 'networkidle' }); await sleep(1000);
  await click(page, page.getByRole('button', { name: /^Mode AI/ }));
  await page.getByRole('heading', { name: 'Diagnosis AI per siswa' }).waitFor({ timeout: 30000 });
  await label(page, 'data sintetis');
  const card = page.locator('section[aria-label="Diagnosis AI per siswa"] div.rounded-lg').filter({ has: page.getByText('DEMO-11', { exact: true }) }).first();
  await card.scrollIntoViewIfNeeded(); await sleep(1500);
  const row = card.locator('tr').filter({ hasText: /^Soal 12/ }).first();
  await row.scrollIntoViewIfNeeded(); await page.mouse.wheel(0, 120); await sleep(800);
  await moveTo(page, row, { pause: 800 });
  await highlight(page, row, 'Soal 12: benar dan yakin. Aturan v1: Paham. AI: Miskonsepsi'); await sleep(5000); await clearHl(page);
  const rows = card.locator('tr'); const n = await rows.count();
  await highlight(page, rows.nth(0), 'riwayatnya: berkali-kali salah dengan yakin'); await sleep(3500); await clearHl(page);
  if (n > 3) { await highlight(page, row, 'Soal 12'); await sleep(2000); }
});

await clip('c07_edge_live', async (page) => {
  await loginAs(page, 'RAHASIA_password_gurutes.txt');
  // warm-up: the first call on a fresh serverless instance loads the models (≈3 s); the recorded click is the next one
  for (let w = 0; w < 2; w++) await page.request.post(`${BASE}/api/sessions/${process.env.REC_SESSION}/groups`, { data: { action: 'generate' }, timeout: 60000 });
  await page.goto(`${BASE}/dashboard/sessions/${process.env.REC_SESSION}/results`, { waitUntil: 'networkidle' }); await sleep(1500);
  const btn = page.getByRole('button', { name: /Generate Kelompok Remedial/ });
  timings.c07_click_s = (Date.now() - T0) / 1000;
  await moveTo(page, btn, { pause: 900 });
  const t0 = Date.now();
  const respP = page.waitForResponse((r) => r.url().includes('/groups') && r.request().method() === 'POST', { timeout: 60000 });
  await page.mouse.down(); await sleep(80); await page.mouse.up();
  const resp = await respP; const ms = Date.now() - t0; timings.c07_generate_ms = ms; timings.c07_status = resp.status();
  await label(page, `dihitung live: ${(ms / 1000).toFixed(2).replace('.', ',')} detik (diukur di klip ini)`);
  await page.waitForLoadState('networkidle'); await sleep(1500);
  await click(page, page.getByRole('button', { name: /^Mode AI/ }));
  await page.getByTestId('ml-model-version').waitFor({ timeout: 30000 }); await sleep(800);
  await highlight(page, page.getByTestId('ml-model-version'), 'versi model edge'); await sleep(3000); await clearHl(page);
  await highlight(page, page.getByTestId('ml-edge-note'), 'tiga lapis, tanpa server GPU'); await sleep(3500); await clearHl(page);
  await scrollSlow(page, 600, 40, 30); await sleep(2500);
});

await clip('c08_kelompok_lkpd', async (page) => {
  await loginAs(page, 'RAHASIA_password_gurutes.txt');
  await page.goto(`${BASE}/dashboard/sessions/${process.env.REC_SESSION}/results`, { waitUntil: 'networkidle' }); await sleep(1500);
  const h = page.getByRole('heading', { name: /Kelompok Remedial/ }).first();
  await h.scrollIntoViewIfNeeded(); await page.mouse.wheel(0, -120); await sleep(1500);
  await highlight(page, h, 'kelompok remedial'); await sleep(2500); await clearHl(page);
  const dl = page.getByRole('button', { name: /Unduh PDF|Unduh LKPD/ }).first();
  if (await dl.count()) {
    const dP = page.waitForEvent('download', { timeout: 20000 }).catch(() => null);
    await click(page, dl, { pause: 800 }); const d = await dP; timings.c08_download = d ? d.suggestedFilename() : null;
    await sleep(2500);
  }
});

await clip('c09_metodologi', async (page) => {
  await page.goto(BASE + '/metodologi', { waitUntil: 'networkidle' }); await sleep(2000);
  await scrollSlow(page, 520, 50, 30); await sleep(2500);
  await scrollSlow(page, 700, 60, 30); await sleep(2500);
  const h = page.locator('#belum-berhasil'); await h.scrollIntoViewIfNeeded(); await page.mouse.wheel(0, -100); await sleep(800);
  await highlight(page, h.locator('xpath=following-sibling::ul[1]'), 'Yang belum berhasil'); await sleep(4000); await clearHl(page);
});

await clip('c10_github', async (page) => {
  await page.goto('https://github.com/muhammadkiro516-netizen/remediaide', { waitUntil: 'networkidle' }); await sleep(2000);
  const readme = page.locator('article.markdown-body').first();
  await readme.scrollIntoViewIfNeeded().catch(() => {}); await sleep(1500);
  await scrollSlow(page, 500, 40, 30); await sleep(2000);
  const badge = page.locator('article img[alt="CI"]').first();
  if (await badge.count()) { await highlight(page, badge, 'CI hijau: tes ML + web + notebook'); await sleep(3000); await clearHl(page); }
  await page.goto('https://colab.research.google.com/github/muhammadkiro516-netizen/remediaide/blob/main/ml/notebooks/00_demo_cepat.ipynb', { waitUntil: 'domcontentloaded' });
  await sleep(9000); await scrollSlow(page, 600, 40, 40); await sleep(3000);
});

writeFileSync(join(OUT, 'timings.json'), JSON.stringify(timings, null, 1));
console.log('timings', JSON.stringify(timings));
