import { writeFileSync } from 'node:fs'

import { expect, type Page, test } from '@playwright/test'

import { isAccepted, type Place } from './accepted.ts'
import { detect, type Finding } from './detector.ts'

const DEFAULT_DEBUGGING_PORT = 9333
const PICTURE_TIMEOUT_MS = 10_000
const LONGEST_SCAN_MS = 5000
const MOST_SCANS = 6
const HIDDEN_FROM_THE_SCAN = 'data-impeccable-ignore'
const WHOLE_PAGE = 'the page'
const AND_MORE = /\(and (\d+) more\)$/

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

async function showAgain(page: Page): Promise<void> {
  await page.evaluate((attribute) => {
    for (const element of document.querySelectorAll(`[${attribute}]`)) {
      element.removeAttribute(attribute)
    }
  }, HIDDEN_FROM_THE_SCAN)
}

function keyOf({ antipattern, selector }: Finding): string {
  return `${antipattern} ${selector}`
}

async function scanAgain(
  page: Page,
  before: Finding[],
  scansLeft: number,
  accepted: (found: Finding) => boolean,
): Promise<Finding[]> {
  const places = before.filter(({ selector }) => selector !== '')
  if (places.length === 0 || (scansLeft <= 0 && !places.some(accepted))) {
    return before
  }
  await hideFromTheScan(page, places)
  const known = new Set(before.map(keyOf))
  const more = (await scan(page)).filter((found) => !known.has(keyOf(found)))
  return [...before, ...(await scanAgain(page, more, scansLeft - 1, accepted))]
}

function counted(found: Finding[]): number {
  return found.reduce(
    (sum, { snippet }) => sum + 1 + Number(AND_MORE.exec(snippet)?.[1] ?? 0),
    0,
  )
}

function hiddenInside(first: Finding[], found: Finding[]): Finding[] {
  return [...new Set(first.map(({ antipattern }) => antipattern))].flatMap(
    (rule) => {
      const places = found.filter(({ antipattern }) => antipattern === rule)
      const said = counted(
        first.filter(({ antipattern }) => antipattern === rule),
      )
      const missing = said - places.length
      const [outer] = places
      return outer === undefined || missing <= 0
        ? []
        : [
            {
              ...outer,
              selector: `inside ${outer.selector || WHOLE_PAGE}`,
              snippet: `${missing} more like it, that the scanner does not name`,
              line: missing,
            },
          ]
    },
  )
}

function placeOn(page: Page, found: Finding): Place {
  const where = found.selector || WHOLE_PAGE
  const text = found.snippet.replace(AND_MORE, '').trim()
  return {
    rule: found.antipattern,
    where,
    page: new URL(page.url()).pathname,
    number: found.line || 1,
    text: `${found.antipattern}: ${text}, at ${where}`,
  }
}

async function everyPlace(page: Page): Promise<Place[]> {
  const first = await scan(page)
  if (first.length === 0) {
    return []
  }
  test.setTimeout(test.info().timeout + MOST_SCANS * LONGEST_SCAN_MS)
  const accepted = (found: Finding) => isAccepted(placeOn(page, found))
  const found = await scanAgain(page, first, MOST_SCANS, accepted)
  await showAgain(page)
  const allAccepted = found.every(accepted)
  return [...found, ...(allAccepted ? hiddenInside(first, found) : [])].map(
    (each) => placeOn(page, each),
  )
}

function keepFound(places: Place[], name: string, page: Page): void {
  const width = page.viewportSize()?.width ?? 'full'
  writeFileSync(
    test.info().outputPath(`found-${name}-${width}.json`),
    JSON.stringify(
      places.map((place) => ({ ...place, accepted: isAccepted(place) })),
      null,
      2,
    ),
  )
}

export async function expectCleanDesign(
  page: Page,
  name = 'screen',
): Promise<void> {
  await keepPicture(page, name)
  const places = await everyPlace(page)
  keepFound(places, name, page)

  expect(
    places.filter((place) => !isAccepted(place)).map(({ text }) => text),
    'The rendered page has design problems. Fix the design; do not remove the scan. If the user has said that they want it this way, `make accept` writes that down for one place.',
  ).toEqual([])
}
