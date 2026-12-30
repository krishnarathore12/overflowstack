import { defineConfig, devices } from '@playwright/test'

import { debuggingPort } from './design-scan.ts'

const apiPort = process.env.API_PORT ?? '8000'
const webPort = process.env.WEB_PORT ?? '4173'
const apiCommand = process.env.API_COMMAND ?? 'make -s -C .. dev-api'
const withApi = process.env.WITHOUT_API !== '1'
const startupTimeoutMs = 60_000
const nowInTheGuideTest =
  /design\.spec\.ts (?:(?:what opens in )?the design guide looks right on a (?:desktop|phone) in (?:light|dark)|default controls share height, corners and text size on a (?:desktop|phone))\s*$/

const api = {
  command: apiCommand,
  url: `http://127.0.0.1:${apiPort}/api/health`,
  reuseExistingServer: false,
  timeout: startupTimeoutMs,
}
const site = {
  command: 'pnpm preview',
  url: `http://127.0.0.1:${webPort}`,
  reuseExistingServer: false,
  timeout: startupTimeoutMs,
}

export default defineConfig({
  testDir: './e2e',
  outputDir: './test-results/pages',
  grepInvert: nowInTheGuideTest,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: true,
  reporter: [
    ['list'],
    ['json', { outputFile: './test-results/pages/report.json' }],
  ],
  use: {
    baseURL: `http://127.0.0.1:${webPort}`,
    trace: 'retain-on-failure',
    launchOptions: { args: [`--remote-debugging-port=${debuggingPort}`] },
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: withApi ? [api, site] : [site],
})
