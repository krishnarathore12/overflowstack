import { expect, type Page, test } from '@playwright/test'

import { detect } from './detector.ts'

const DEFAULT_DEBUGGING_PORT = 9333
const PICTURE_TIMEOUT_MS = 10_000

export const debuggingPort = Number(
  process.env.BROWSER_DEBUGGING_PORT ?? DEFAULT_DEBUGGING_PORT,
)

export async function keepPicture(page: Page, name = 'screen'): Promise<void> {
  const width = page.viewportSize()?.width ?? 'full'
  await page.screenshot({
    path: test.info().outputPath(`${name}-${width}.png`),
    fullPage: name === 'screen',
    timeout: PICTURE_TIMEOUT_MS,
  })
}

export async function expectCleanDesign(
  page: Page,
  name = 'screen',
): Promise<void> {
  await keepPicture(page, name)
  const findings = await detect([
    '--cdp',
    String(debuggingPort),
    '--target',
    page.url(),
  ])

  expect(
    findings.map(({ antipattern, snippet }) => `${antipattern}: ${snippet}`),
    'The rendered page has design problems. Fix the design; do not remove the scan.',
  ).toEqual([])
}
