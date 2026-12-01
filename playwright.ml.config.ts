// Local run of tests/e2e/ml-mode.spec.ts and pilot-dry-run.spec.ts with the installed Google Chrome (bundled Chromium may not launch on new macOS).
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  testMatch: /(ml-mode|pilot-dry-run|judge|edge-ml|teacher-correction)\.spec\.ts/,
  timeout: 60_000,
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:3000', channel: 'chrome', headless: true,
    // Vercel preview deployments are protected; VERCEL_BYPASS = "Protection Bypass for Automation" secret (never committed)
    extraHTTPHeaders: process.env.VERCEL_BYPASS
      ? { 'x-vercel-protection-bypass': process.env.VERCEL_BYPASS, 'x-vercel-set-bypass-cookie': 'samesitenone' }
      : undefined,
  },
});
