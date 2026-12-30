import { defineConfig } from '@playwright/test'

import pages from './playwright.config.ts'

export default defineConfig({
  ...pages,
  testDir: '.',
  testMatch: 'guide-test.ts',
  outputDir: './test-results/guide',
  reporter: [
    ['list'],
    ['json', { outputFile: './test-results/guide/report.json' }],
  ],
})
