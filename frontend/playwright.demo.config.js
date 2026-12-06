import { defineConfig, devices } from '@playwright/test'
export default defineConfig({
  testDir: './tests/demo',
  outputDir: '../.local/demo/browser-results',
  timeout: 120000,
  expect: { timeout: 15000 },
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:18081', trace: 'off' },
  projects: [{ name: 'demo-chromium', use: { ...devices['Desktop Chrome'] } }],
})
