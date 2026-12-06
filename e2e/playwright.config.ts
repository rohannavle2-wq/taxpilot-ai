import { defineConfig, devices } from '@playwright/test'

/**
 * Two engines, as the launch checklist requires.
 *
 * NOTE (sandbox limitation, recorded in docs/launch-report.md): WebKit in the
 * build container crashes on any navigation, including a static text file, so
 * the webkit project is defined but skipped there. It runs normally on a
 * developer machine or CI with `npx playwright install webkit`.
 */
const BASE_URL = process.env.TAXPILOT_BASE_URL || 'http://127.0.0.1:8000'

export default defineConfig({
  testDir: './tests',
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  use: {
    baseURL: BASE_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
  },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    {
      name: 'chromium',
      dependencies: ['setup'],
      use: { ...devices['Desktop Chrome'], storageState: '.auth/demo.json' },
    },
    {
      name: 'webkit',
      dependencies: ['setup'],
      use: { ...devices['Desktop Safari'], storageState: '.auth/demo.json' },
      // Skip only where WebKit cannot navigate at all (container limitation).
      grep: process.env.TAXPILOT_SKIP_WEBKIT ? /$^/ : undefined,
    },
  ],
})
