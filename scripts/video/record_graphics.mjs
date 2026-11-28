// B4: record each graphics HTML page (graphics.py) as a 1920×1080 clip. node scripts/video/record_graphics.mjs <htmldir> <outdir>
import { chromium } from '@playwright/test';
import { mkdirSync, readdirSync, readFileSync, renameSync } from 'fs';
import { join } from 'path';
const [dir, out] = process.argv.slice(2); mkdirSync(out, { recursive: true });
const b = await chromium.launch({ channel: 'chrome' });
for (const f of readdirSync(dir).filter((x) => x.endsWith('.html') && !x.includes('caption'))) {
  const dur = Number(/name="dur" content="(\d+)"/.exec(readFileSync(join(dir, f), 'utf8'))[1]);
  const tmp = join(out, '_t_' + f); mkdirSync(tmp, { recursive: true });
  const ctx = await b.newContext({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: tmp, size: { width: 1920, height: 1080 } } });
  const p = await ctx.newPage();
  await p.goto('file://' + join(dir, f), { waitUntil: 'networkidle' });
  await p.waitForTimeout(dur * 1000 + 600);
  await ctx.close();
  const v = readdirSync(tmp).find((x) => x.endsWith('.webm')); renameSync(join(tmp, v), join(out, f.replace('.html', '.webm')));
  console.log('recorded', f, dur);
}
await b.close();
