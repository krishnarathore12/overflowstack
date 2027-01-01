import { writeFileSync } from 'node:fs'

import { expect, type Page, test } from '@playwright/test'
import { z } from 'zod'

import { isAccepted, type Place } from './accepted.ts'
import { detect, type Finding } from './detector.ts'
import { brokenLayout } from './layout-check.ts'

const DEFAULT_DEBUGGING_PORT = 9333
const PICTURE_TIMEOUT_MS = 10_000
const LONGEST_MOVE_MS = 2000
const LONGEST_SCAN_MS = 5000
const MOST_SCANS = 6
const HIDDEN_FROM_THE_SCAN = ['data-impeccable', 'ignore'].join('-')
const AS_IT_WAS = 'data-before-the-scan'
const WHOLE_PAGE = 'the page'
const AND_MORE = /\(and (\d+) more\)$/

export const debuggingPort = Number(
  process.env.BROWSER_DEBUGGING_PORT ?? DEFAULT_DEBUGGING_PORT,
)

async function settled(page: Page): Promise<void> {
  const still = page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter(({ effect }) => effect?.getTiming().iterations !== Infinity)
        .map((animation) => animation.finished.catch(() => animation)),
    ).then(() => true),
  )
  await Promise.race([still, page.waitForTimeout(LONGEST_MOVE_MS)])
}

export async function keepPicture(
  page: Page,
  name = 'screen',
  fullPage = true,
): Promise<void> {
  await settled(page)
  const width = page.viewportSize()?.width ?? 'full'
  await page.screenshot({
    path: test.info().outputPath(`${name}-${width}.png`),
    fullPage,
    animations: 'disabled',
    timeout: PICTURE_TIMEOUT_MS,
  })
}

function scan(page: Page): Promise<Finding[]> {
  return detect(['--cdp', String(debuggingPort), '--target', page.url()])
}

async function hideFromTheScan(page: Page, found: Finding[]): Promise<void> {
  await page.evaluate(
    ({ places, attribute, kept }) => {
      for (const { selector, antipattern } of places) {
        const element = document.querySelector(selector)
        const hidden = element?.getAttribute(attribute)
        if (element?.hasAttribute(kept) === false) {
          element.setAttribute(kept, hidden ?? '')
        }
        element?.setAttribute(
          attribute,
          [hidden, antipattern].filter(Boolean).join(' '),
        )
      }
    },
    {
      places: found,
      attribute: HIDDEN_FROM_THE_SCAN,
      kept: AS_IT_WAS,
    },
  )
}

async function showAgain(page: Page): Promise<void> {
  await page.evaluate(
    ({ attribute, kept }) => {
      for (const element of document.querySelectorAll(`[${kept}]`)) {
        const before = element.getAttribute(kept) ?? ''
        element.removeAttribute(kept)
        element.removeAttribute(attribute)
        if (before !== '') {
          element.setAttribute(attribute, before)
        }
      }
    },
    { attribute: HIDDEN_FROM_THE_SCAN, kept: AS_IT_WAS },
  )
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

async function layoutPlaces(page: Page): Promise<Place[]> {
  const { pathname } = new URL(page.url())
  return (await brokenLayout(page)).map(({ rule, where, text }) => ({
    rule,
    where,
    page: pathname,
    number: 1,
    text: `${rule}: ${text}, at ${where}`,
  }))
}

async function notSaidYet(
  page: Page,
  layout: Place[],
  scanned: Place[],
): Promise<Place[]> {
  const said = scanned
    .filter(({ rule }) => rule === 'text-overflow')
    .map(({ where }) => where)
  if (layout.length === 0 || said.length === 0) {
    return layout
  }
  const isNew = await page.evaluate(
    ({ ours, theirs }) => {
      const known = new Set(
        theirs.map((where) => document.querySelector(where)),
      )
      return ours.map(
        ({ rule, where }) =>
          rule !== 'text-runs-out' || !known.has(document.querySelector(where)),
      )
    },
    { ours: layout, theirs: said },
  )
  return layout.filter((_, index) => isNew[index])
}

function keepFound(places: Place[], name: string, page: Page): void {
  const width = page.viewportSize()?.width ?? 'full'
  writeFileSync(
    test.info().outputPath(`found-${name}-${width}.json`),
    JSON.stringify(
      {
        page: new URL(page.url()).pathname,
        places: places.map((place) => ({
          ...place,
          accepted: isAccepted(place),
        })),
      },
      null,
      2,
    ),
  )
}

export async function expectCleanDesign(
  page: Page,
  name = 'screen',
  fullPage = true,
): Promise<void> {
  await keepPicture(page, name, fullPage)
  const scanned = await everyPlace(page)
  const places = [
    ...scanned,
    ...(await notSaidYet(page, await layoutPlaces(page), scanned)),
  ]
  keepFound(places, name, page)

  expect(
    places.filter((place) => !isAccepted(place)).map(({ text }) => text),
    'The rendered page has design problems. Fix the design; do not remove the scan. If the user has said that they want it this way, `make accept` writes that down for one place.',
  ).toEqual([])
}

const jumpsSchema = z.array(
  z.object({ name: z.string(), across: z.number(), down: z.number() }),
)
const SMALLEST_JUMP_PX = 2
const JUMPS = 'jumpsSeen'
const WATCHER = 'jumpWatcher'

export async function expectNothingJumps(
  page: Page,
  doing: string,
  action: () => Promise<void>,
): Promise<void> {
  await page.evaluate(async () => {
    await Promise.all(
      [...document.fonts].map((face) => face.load().catch(() => face)),
    )
    await document.fonts.ready
    await new Promise((done) => {
      requestAnimationFrame(() => requestAnimationFrame(done))
    })
  })
  await page.evaluate(
    ({ jumps, watching }) => {
      const seen: { name: string; across: number; down: number }[] = []
      const watcher = new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          const sources: unknown = Reflect.get(entry, 'sources')
          for (const source of Array.isArray(sources) ? sources : []) {
            const node: unknown = Reflect.get(source, 'node')
            const before: unknown = Reflect.get(source, 'previousRect')
            const after: unknown = Reflect.get(source, 'currentRect')
            const element =
              node instanceof Element
                ? node
                : node instanceof Node
                  ? node.parentElement
                  : null
            if (
              !(before instanceof DOMRectReadOnly) ||
              !(after instanceof DOMRectReadOnly)
            ) {
              continue
            }
            const slot = element?.getAttribute('data-slot')
            const text = (element?.textContent ?? '').trim().slice(0, 40)
            seen.push({
              name:
                element === null
                  ? 'a part that is gone now'
                  : [
                      `${element.localName}${element.id === '' ? '' : `#${element.id}`}`,
                      slot === null || slot === undefined
                        ? ''
                        : `[data-slot=${slot}]`,
                      text === '' ? '' : ` "${text}"`,
                    ].join(''),
              across: Math.round(after.x - before.x),
              down: Math.round(after.y - before.y),
            })
          }
        }
      })
      watcher.observe({ type: 'layout-shift' })
      Reflect.set(window, jumps, seen)
      Reflect.set(window, watching, watcher)
    },
    { jumps: JUMPS, watching: WATCHER },
  )
  await action()
  const seen = await page.evaluate(
    async ({ jumps, watching }) => {
      await new Promise((done) => {
        requestAnimationFrame(() => requestAnimationFrame(done))
      })
      const watcher: unknown = Reflect.get(window, watching)
      if (watcher instanceof PerformanceObserver) {
        watcher.disconnect()
      }
      const found: unknown = Reflect.get(window, jumps)
      return found
    },
    { jumps: JUMPS, watching: WATCHER },
  )
  const jumps = jumpsSchema.parse(seen)

  expect(
    jumps
      .filter(
        ({ across, down }) =>
          Math.max(Math.abs(across), Math.abs(down)) >= SMALLEST_JUMP_PX,
      )
      .map(
        ({ name, across, down }) =>
          `${name} jumped ${across} px across and ${down} px down`,
      ),
    `Something jumped while ${doing}. Keep the space that the new part needs, or show it over the page, as a menu does.`,
  ).toEqual([])
}
