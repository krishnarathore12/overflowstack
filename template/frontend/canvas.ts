import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  renameSync,
  rmSync,
  writeFileSync,
} from 'node:fs'
import { basename, dirname, join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

import { type Browser, chromium, type Page } from '@playwright/test'
import tailwindcss from '@tailwindcss/vite'
import { format } from 'prettier'
import { build, createServer } from 'vite'

const frontend = fileURLToPath(new URL('.', import.meta.url))
const root = join(frontend, '..')
const DESIGNS = join(root, 'design')
const WORK = join(frontend, 'test-results', 'canvas')
const HOST = '127.0.0.1'
const STYLES = 'styles.css'
const PARTS = 'parts'
const SCREEN = { width: 1280, height: 800 }
const WAIT_MS = 10_000
const MARK =
  '/* Written by make canvas, which replaces this file on each run. */'
const OPENERS = [
  'main [aria-haspopup]:not([aria-haspopup="false"]):enabled',
  'main [role="combobox"]:enabled',
].join(', ')
const OPENED = [
  '[role="dialog"]',
  '[role="alertdialog"]',
  '[role="menu"]',
  '[role="listbox"]',
].join(', ')
const ENTITIES: Record<string, string> = {
  '&amp;': '&',
  '&lt;': '<',
  '&gt;': '>',
  '&quot;': '"',
  '&#39;': "'",
  '&#x27;': "'",
}
const MARKER_CLASS = /^(?:group|peer)(?:\/|$)/

type Part = { name: string; html: string }

class Refusal extends Error {}

function say(line = ''): void {
  process.stdout.write(`${line}\n`)
}

function shown(path: string): string {
  return relative(root, path)
}

function replaceFile(path: string, text: string): void {
  writeFileSync(`${path}.new`, text)
  renameSync(`${path}.new`, path)
}

function filesUnder(folder: string, ending: string): string[] {
  return readdirSync(folder, { recursive: true, encoding: 'utf8' })
    .filter((path) => path.endsWith(ending))
    .map((path) => join(folder, path))
    .toSorted()
}

function isOurs(stylesheet: string): boolean {
  return readFileSync(stylesheet, 'utf8').startsWith(MARK)
}

function classesWithStyle(css: string): Set<string> {
  return new Set(
    [...css.matchAll(/\.((?:\\[0-9a-f]{1,6} ?|\\.|[\w-])+)/gi)].map(
      ([, name = '']) =>
        name.replaceAll(
          /\\(?:([0-9a-f]{1,6}) ?|(.))/gi,
          (_, code: string | undefined, plain: string) =>
            code === undefined
              ? plain
              : String.fromCodePoint(Number.parseInt(code, 16)),
        ),
    ),
  )
}

function classesUsed(paths: string[]): Set<string> {
  return new Set(
    paths.flatMap((path) =>
      [
        ...readFileSync(path, 'utf8').matchAll(
          /\sclass\s*=\s*(?:"([^"]*)"|'([^']*)')/g,
        ),
      ].flatMap(([, double, single]) =>
        (double ?? single ?? '')
          .replaceAll(/&(?:amp|lt|gt|quot|#39|#x27);/g, (entity) =>
            String(ENTITIES[entity]),
          )
          .split(/\s+/)
          .filter(Boolean),
      ),
    ),
  )
}

async function buildStyles(folder: string): Promise<string> {
  const work = join(WORK, basename(folder))
  rmSync(work, { recursive: true, force: true })
  mkdirSync(work, { recursive: true })
  const entry = join(work, STYLES)
  const classes = join(work, 'classes.txt')
  writeFileSync(
    classes,
    [...classesUsed(filesUnder(folder, '.html'))].join('\n'),
  )
  const from = (path: string) => JSON.stringify(`./${relative(work, path)}`)
  writeFileSync(
    entry,
    `@import ${from(join(frontend, 'src', 'index.css'))};\n@source ${from(classes)};\n`,
  )
  await build({
    root: frontend,
    configFile: false,
    publicDir: false,
    base: './',
    logLevel: 'error',
    plugins: [tailwindcss()],
    build: {
      outDir: join(work, 'built'),
      cssMinify: false,
      assetsInlineLimit: 0,
      rolldownOptions: {
        input: entry,
        output: { assetFileNames: '[name][extname]' },
      },
    },
  })
  return join(work, 'built')
}

function withoutStyle(folder: string, css: string): string[] {
  const drawn = filesUnder(folder, '.html')
  const parts = drawn.filter((path) => path.startsWith(join(folder, PARTS)))
  const known = classesWithStyle(css)
  const fromParts = classesUsed(parts)
  return [...classesUsed(drawn)]
    .filter(
      (name) =>
        !known.has(name) && !fromParts.has(name) && !MARKER_CLASS.test(name),
    )
    .toSorted()
}

async function writeStyles(folder: string): Promise<void> {
  const main = join(folder, STYLES)
  if (existsSync(main) && !isOurs(main)) {
    throw new Refusal(
      `${shown(main)} was not written by this command, so it stays as it is. Rename it, or choose another name.`,
    )
  }
  const built = await buildStyles(folder)
  const css = readFileSync(join(built, STYLES), 'utf8')
  const copies = filesUnder(folder, '.css').filter(
    (path) => path !== main && isOurs(path),
  )
  for (const path of [main, ...copies]) {
    for (const file of readdirSync(built).filter((name) => name !== STYLES)) {
      copyFileSync(join(built, file), join(dirname(path), file))
    }
    replaceFile(path, `${MARK}\n${css}`)
    say(`wrote ${shown(path)}`)
  }
  const plain = withoutStyle(folder, css)
  if (plain.length > 0) {
    say()
    say(`These classes in the drawings have no style: ${plain.join(', ')}`)
    say(
      "They are misspelled, or not in the design system, such as one of Tailwind's own colours, so they change nothing.",
    )
  }
}

async function openGuide(browser: Browser, address: string): Promise<Page> {
  const page = await browser.newPage({
    viewport: SCREEN,
    reducedMotion: 'reduce',
  })
  await page.route(
    ({ pathname }) => pathname.startsWith('/api/'),
    (route) => route.abort(),
  )
  await page.goto(address)
  await page
    .getByRole('heading', { name: 'Design system', level: 1 })
    .waitFor({ timeout: WAIT_MS })
  return page
}

function closedParts(page: Page): Promise<Part[]> {
  return page.locator('main section').evaluateAll((sections) =>
    sections.map((section) => ({
      name: section.querySelector('h2')?.textContent ?? 'part',
      html: section.outerHTML,
    })),
  )
}

async function openedPart(
  browser: Browser,
  address: string,
  index: number,
): Promise<Part> {
  const page = await openGuide(browser, address)
  const opener = page.locator(OPENERS).nth(index)
  const name = await opener.evaluate(
    (element) => element.closest('section')?.querySelector('h2')?.textContent,
  )
  await page.evaluate(() => {
    for (const element of document.body.children) {
      element.setAttribute('data-canvas-before', '')
    }
  })
  await opener.click()
  await page
    .locator(OPENED)
    .filter({ visible: true })
    .first()
    .waitFor({ timeout: WAIT_MS })
  const html = await page.evaluate((opened) => {
    const added = document.querySelectorAll(
      'body > :not([data-canvas-before], [data-radix-focus-guard], script, style)',
    )
    const parts = added.length > 0 ? added : document.querySelectorAll(opened)
    return [...parts]
      .map((part) => {
        const copy = part.cloneNode(true)
        if (copy instanceof HTMLElement && copy.style.position === 'fixed') {
          copy.style.position = 'static'
          copy.style.transform = 'none'
        }
        return copy instanceof Element ? copy.outerHTML : ''
      })
      .join('\n')
  }, OPENED)
  return { name: `${name ?? 'part'} open`, html }
}

function fileNames(parts: Part[]): string[] {
  const seen = new Map<string, number>()
  return parts.map(({ name }) => {
    const plain = name
      .toLowerCase()
      .replaceAll(/[^a-z0-9]+/g, '-')
      .replaceAll(/^-|-$/g, '')
    const count = (seen.get(plain) ?? 0) + 1
    seen.set(plain, count)
    return count === 1 ? `${plain}.html` : `${plain}-${count}.html`
  })
}

async function readGuide(): Promise<{ parts: Part[]; screen: string }> {
  const server = await createServer({
    root: frontend,
    configFile: join(frontend, 'vite.config.ts'),
    logLevel: 'error',
    server: { host: HOST, port: 0, strictPort: false, open: false },
  })
  const browser = await chromium.launch()
  try {
    await server.listen()
    const where = server.httpServer?.address()
    if (where === null || where === undefined || typeof where === 'string') {
      throw new Error('The page server did not start.')
    }
    const address = `http://${HOST}:${where.port}/design`
    const page = await openGuide(browser, address)
    const screen = await page.evaluate(() => {
      const main = document.querySelector('main')?.className ?? ''
      const header = document.querySelector('header')?.outerHTML ?? ''
      return `${header}<main data-name="Page" class="${main}"></main>`
    })
    const openers = await page.locator(OPENERS).all()
    const opened = openers.map((_, index) =>
      openedPart(browser, address, index),
    )
    const parts = await Promise.all([closedParts(page), ...opened])
    return { parts: parts.flat(), screen }
  } finally {
    await browser.close()
    await server.close()
  }
}

function pretty(html: string): Promise<string> {
  return format(html, { parser: 'html', printWidth: 120 })
}

async function writeParts(folder: string, parts: Part[]): Promise<void> {
  const names = fileNames(parts)
  const files = await Promise.all(parts.map(({ html }) => pretty(html)))
  mkdirSync(join(folder, PARTS), { recursive: true })
  for (const [index, file] of names.entries()) {
    writeFileSync(join(folder, PARTS, file), files[index] ?? '')
  }
  say(`parts to copy, in ${shown(join(folder, PARTS))}: ${names.join(', ')}`)
}

async function writeScreen(
  folder: string,
  name: string,
  screen: string,
): Promise<void> {
  const page = await pretty(
    `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>${name}</title><link rel="stylesheet" href="${STYLES}"></head><body>${screen}</body></html>`,
  )
  const design = {
    version: 1,
    screens: [
      { id: 'screen', name, file: 'screen.html', x: 0, y: 0, ...SCREEN },
    ],
  }
  writeFileSync(join(folder, 'screen.html'), page)
  replaceFile(
    join(folder, 'design.json'),
    `${JSON.stringify(design, null, 2)}\n`,
  )
  say(`made ${shown(folder)} with one empty screen, screen.html`)
}

async function canvas(name: string): Promise<void> {
  if (!/^[a-z][a-z0-9_-]*$/.test(name)) {
    throw new Refusal(
      'Name the page in lowercase, as make feature will, such as make canvas name=visits.',
    )
  }
  const folder = join(DESIGNS, `${name}.design`)
  const isNew = !existsSync(join(folder, 'design.json'))
  if (isNew) {
    if (existsSync(folder) && readdirSync(folder).length > 0) {
      throw new Refusal(
        `${shown(folder)} has files but no design.json, so it stays as it is. Choose another name.`,
      )
    }
  }
  if (isNew || !existsSync(join(folder, PARTS))) {
    const { parts, screen } = await readGuide()
    await writeParts(folder, parts)
    if (isNew) {
      await writeScreen(folder, name, screen)
    }
  }
  await writeStyles(folder)
  say()
  say(
    isNew
      ? `Next: draw in ${shown(folder)}, then run this again. It keeps the drawings and adds the style of every class they use.`
      : `The drawings were not changed. To renew ${PARTS}/ after a change to the design system, delete that folder and run this again.`,
  )
}

try {
  await canvas((process.argv[2] ?? '').trim())
} catch (problem) {
  const text = problem instanceof Error ? problem.message : String(problem)
  say(
    /Executable doesn't exist/.test(text)
      ? 'The browser that reads the design guide is not installed. Run `make setup` first.'
      : text,
  )
  process.exitCode = problem instanceof Refusal ? 2 : 1
}
