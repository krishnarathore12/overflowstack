import { defineConfig, devices } from '@playwright/test'

import { debuggingPort } from './design-scan.ts'

const apiPort = process.env.API_PORT ?? '8000'
const webPort = process.env.WEB_PORT ?? '4173'
const apiCommand = process.env.API_COMMAND ?? 'make -s -C .. dev-api'
const startupTimeoutMs = 60_000

export default defineConfig({
  testDir: './e2e',
  outputDir: './test-results',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: true,
  reporter: [['list'], ['json', { outputFile: './test-results/report.json' }]],
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: 'retain-on-failure',
    launchOptions: { args: [`--remote-debugging-port=${debuggingPort}`] },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: apiCommand,
      url: `http://127.0.0.1:${apiPort}/api/health`,
      reuseExistingServer: false,
      timeout: startupTimeoutMs,
    },
    {
      command: 'pnpm preview',
      url: `http://127.0.0.1:${webPort}`,
      reuseExistingServer: false,
      timeout: startupTimeoutMs,
    },
  ],
})
