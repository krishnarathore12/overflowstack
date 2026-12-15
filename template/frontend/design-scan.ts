import { execFile } from 'node:child_process'
import { fileURLToPath } from 'node:url'

import { expect, type Page, test } from '@playwright/test'
import { z } from 'zod'

const FOUND_PROBLEMS_EXIT_CODE = 2
const DEFAULT_DEBUGGING_PORT = 9333

const findingsSchema = z.array(
  z.object({ antipattern: z.string(), snippet: z.string().default('') }),
)

export const debuggingPort = Number(
  process.env.BROWSER_DEBUGGING_PORT ?? DEFAULT_DEBUGGING_PORT,
)

function runDetector(target: string): Promise<string> {
  const detector = fileURLToPath(
    new URL('node_modules/.bin/impeccable', import.meta.url),
  )
  const options = ['--json', '--no-config', '--no-advisory']
  const attach = ['--cdp', String(debuggingPort), '--target', target]
  return new Promise((resolve, reject) => {
    execFile(
      detector,
      ['detect', ...options, ...attach],
      (error, stdout, stderr) => {
        if (error === null || error.code === FOUND_PROBLEMS_EXIT_CODE) {
          resolve(stdout)
        } else {
          reject(new Error(`The design scan did not run: ${stderr}`))
        }
      },
    )
  })
}

export async function expectCleanDesign(page: Page): Promise<void> {
  const width = page.viewportSize()?.width ?? 'full'
  await page.screenshot({
    path: test.info().outputPath(`screen-${width}.png`),
    fullPage: true,
  })
  const output = await runDetector(page.url())
  const problems = findingsSchema
    .parse(JSON.parse(output))
    .map(({ antipattern, snippet }) => `${antipattern}: ${snippet}`)

  expect(
    problems,
    'The rendered page has design problems. Fix the design; do not remove the scan.',
  ).toEqual([])
}
