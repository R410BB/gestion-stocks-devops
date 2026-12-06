import { defineConfig, devices } from '@playwright/test'
export default defineConfig({
  testDir: './tests/e2e', timeout: 120000, expect: { timeout: 15000 }, workers: 1,
  use: { baseURL: process.env.E2E_URL || 'http://localhost:18080', trace: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
