import { expect, type Page, test } from '@playwright/test'

import { detect, type Finding } from './detector.ts'

const DEFAULT_DEBUGGING_PORT = 9333
const PICTURE_TIMEOUT_MS = 10_000
const LONGEST_SCAN_MS = 5000
const MOST_SCANS = 6
const HIDDEN_FROM_THE_SCAN = 'data-impeccable-ignore'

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

function scan(page: Page): Promise<Finding[]> {
  return detect(['--cdp', String(debuggingPort), '--target', page.url()])
}

async function hideFromTheScan(page: Page, found: Finding[]): Promise<void> {
  await page.evaluate(
    ({ places, attribute }) => {
      for (const { selector, antipattern } of places) {
        const element = document.querySelector(selector)
        const hidden = element?.getAttribute(attribute)
        element?.setAttribute(
          attribute,
          [hidden, antipattern].filter(Boolean).join(' '),
        )
      }
    },
    { places: found, attribute: HIDDEN_FROM_THE_SCAN },
  )
}

async function scanAgain(
  page: Page,
  before: Finding[],
  scansLeft: number,
): Promise<Finding[]> {
  const places = before.filter(({ selector }) => selector !== '')
  if (places.length === 0 || scansLeft === 0) {
    return before
  }
  await hideFromTheScan(page, places)
  const known = new Set(before.map(placeOf))
  const more = (await scan(page)).filter((found) => !known.has(placeOf(found)))
  return [...before, ...(await scanAgain(page, more, scansLeft - 1))]
}

function placeOf({ antipattern, selector }: Finding): string {
  return `${antipattern} ${selector}`
}

async function everyPlace(page: Page): Promise<Finding[]> {
  const first = await scan(page)
  if (first.length === 0) {
    return []
  }
  test.setTimeout(test.info().timeout + MOST_SCANS * LONGEST_SCAN_MS)
  const found = await scanAgain(page, first, MOST_SCANS)
  await page.evaluate((attribute) => {
    for (const element of document.querySelectorAll(`[${attribute}]`)) {
      element.removeAttribute(attribute)
    }
  }, HIDDEN_FROM_THE_SCAN)
  return found
}

function described({ antipattern, snippet, selector }: Finding): string {
  const place = selector === '' ? '' : `, at ${selector}`
  return `${antipattern}: ${snippet}${place}`
}

export async function expectCleanDesign(
  page: Page,
  name = 'screen',
): Promise<void> {
  await keepPicture(page, name)
  const findings = await everyPlace(page)

  expect(
    findings.map(described),
    'The rendered page has design problems. Fix the design; do not remove the scan.',
  ).toEqual([])
}
