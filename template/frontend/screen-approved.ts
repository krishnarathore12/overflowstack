import { existsSync, mkdirSync, readdirSync, writeFileSync } from 'node:fs'
import { join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

import { type Browser, chromium, type Page } from '@playwright/test'
import { createServer } from 'vite'

const frontend = fileURLToPath(new URL('.', import.meta.url))
const FEATURES = join(frontend, 'src', 'features')
const APPROVED = join(frontend, '..', 'design')
const DRAFTS = join(frontend, 'test-results', 'screens')
const HOST = '127.0.0.1'
const STATES = [
  { name: 'data', hash: '', atLeastMs: 0 },
  { name: 'empty', hash: '#empty', atLeastMs: 0 },
  { name: 'error', hash: '#error', atLeastMs: 8000 },
]
const SIZES = [
  { name: 'desktop', width: 1280, height: 800 },
  { name: 'phone', width: 390, height: 844 },
]
const LOOKS_BAR = join(frontend, '.looks', 'bar')
const LOADING = [
  '[data-slot="skeleton"]',
  '[data-slot="spinner"]',
  '[aria-busy="true"]',
  '[role="progressbar"]:not([aria-valuenow])',
].join(', ')
const LONGEST_WAIT_MS = 20_000
const STILL_MS = 600

class Refusal extends Error {}

function say(line: string): void {
  process.stdout.write(`${line}\n`)
}

function requireSample(feature: string): void {
  if (!/^[a-z][a-z0-9_]*$/.test(feature)) {
    throw new Refusal(
      'Name the feature that has the screen, such as name=refunds.',
    )
  }
  const folders = existsSync(FEATURES) ? readdirSync(FEATURES) : []
  if (!folders.includes(feature)) {
    throw new Refusal(
      `There is no feature '${feature}' in frontend/src/features. There are: ${folders.toSorted().join(', ')}.`,
    )
  }
  if (!existsSync(join(FEATURES, feature, 'sample.ts'))) {
    throw new Refusal(
      `frontend/src/features/${feature}/sample.ts is missing. The pictures are taken with made-up data, so that they show the same thing each time. The build-feature skill has the steps.`,
    )
  }
}

async function settled(page: Page, atLeastMs: number): Promise<void> {
  await page
    .locator('h1')
    .first()
    .waitFor({ timeout: LONGEST_WAIT_MS })
    .catch(() => {
      throw new Refusal(`${page.url()} never showed a page title.`)
    })
  await page
    .waitForFunction(
      ({ loading, still, atLeast }) => {
        const now = document.body.innerHTML
        const at = performance.now()
        if (Reflect.get(globalThis, 'lastSeen') !== now) {
          Reflect.set(globalThis, 'lastSeen', now)
          Reflect.set(globalThis, 'lastChange', at)
        }
        return (
          at > atLeast &&
          document.querySelector(loading) === null &&
          at - Number(Reflect.get(globalThis, 'lastChange')) > still
        )
      },
      { loading: LOADING, still: STILL_MS, atLeast: atLeastMs },
      { timeout: LONGEST_WAIT_MS, polling: 100 },
    )
    .catch(() => {
      throw new Refusal(
        `${page.url()} was still loading after ${LONGEST_WAIT_MS / 1000} seconds.`,
      )
    })
  await page.evaluate(() => document.fonts.ready)
}

async function picture(
  browser: Browser,
  address: string,
  size: (typeof SIZES)[number],
  atLeastMs: number,
): Promise<{ text: string; body: Buffer }> {
  const page = await browser.newPage({
    viewport: { width: size.width, height: size.height },
    reducedMotion: 'reduce',
  })
  await page.route(
    ({ pathname }) => pathname.startsWith('/api/'),
    (route) => route.abort(),
  )
  await page.goto(address)
  await settled(page, atLeastMs)
  const text = await page.locator('body').innerText()
  const body = await page.screenshot({ fullPage: true, animations: 'disabled' })
  await page.close()
  return { text, body }
}

async function pictures(
  browser: Browser,
  address: string,
): Promise<Map<string, Buffer>> {
  const wanted = SIZES.flatMap((size) =>
    STATES.map((state) => ({ size, state })),
  )
  const taken = await Promise.all(
    wanted.map(({ size, state }) =>
      picture(browser, `${address}${state.hash}`, size, state.atLeastMs),
    ),
  )
  const texts = STATES.map((_, index) => taken[index]?.text)
  for (const [index, { name, hash }] of STATES.entries()) {
    const same = texts.indexOf(texts[index])
    if (same !== index) {
      throw new Refusal(
        `${name}: the page at ${hash} says the same as the ${STATES[same]?.name} one. sample.ts must answer with nothing for #empty and fail for #error.`,
      )
    }
  }
  return new Map(
    wanted.map(({ size, state }, index) => [
      `${state.name}-${size.name}.png`,
      taken[index]?.body ?? Buffer.alloc(0),
    ]),
  )
}

async function save(feature: string, draft: boolean): Promise<void> {
  if (existsSync(LOOKS_BAR)) {
    throw new Refusal(
      'A look is still being chosen, so the page shows colours and a font the project does not have yet. Finish it with make looks pick="...", or keep the look as it is with make looks pick=none.',
    )
  }
  requireSample(feature)
  const server = await createServer({
    root: frontend,
    configFile: join(frontend, 'vite.config.ts'),
    logLevel: 'error',
    server: { host: HOST, port: 0, strictPort: false, open: false },
  })
  try {
    await server.listen()
    const where = server.httpServer?.address()
    if (where === null || where === undefined || typeof where === 'string') {
      throw new Error('The page server did not start.')
    }
    const browser = await chromium.launch()
    try {
      const route = feature.replaceAll('_', '-')
      const taken = await pictures(
        browser,
        `http://${HOST}:${where.port}/${route}`,
      )
      const folder = join(draft ? DRAFTS : APPROVED, feature)
      mkdirSync(folder, { recursive: true })
      for (const [name, body] of taken) {
        writeFileSync(join(folder, name), body)
      }
      const shown = relative(join(frontend, '..'), folder)
      for (const name of taken.keys()) {
        say(`${shown}/${name}`)
      }
      say('')
      say(
        draft
          ? 'Open each picture and fix what looks wrong. Then ask the user to look at the page.'
          : `Next: build the database and API, use api.ts in hooks.ts, and delete frontend/src/features/${feature}/sample.ts. Then compare the finished screen with these pictures, as the review-ui skill says.`,
      )
    } finally {
      await browser.close()
    }
  } finally {
    await server.close()
  }
}

try {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: { draft: { type: 'boolean', default: false } },
  })
  await save((positionals[0] ?? '').trim(), values.draft)
} catch (problem) {
  const text = problem instanceof Error ? problem.message : String(problem)
  say(
    /Executable doesn't exist/.test(text)
      ? 'The browser that takes the pictures is not installed. Run `make setup` first.'
      : text,
  )
  say('No picture was saved.')
  process.exitCode = problem instanceof Refusal ? 2 : 1
}
