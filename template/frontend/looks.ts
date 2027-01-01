import { spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readFileSync,
  renameSync,
  rmSync,
  writeFileSync,
} from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

import { type Browser, chromium, type Page } from '@playwright/test'
import { z } from 'zod'

const frontend = fileURLToPath(new URL('.', import.meta.url))
const LOOKS = join(frontend, '.looks')
const PALETTES = join(LOOKS, 'palettes.json')
const BAR = join(LOOKS, 'bar')
const NEW_BAR = join(LOOKS, 'new-bar')
const DOWNLOADS = join(LOOKS, 'downloads')
const OPTIONS = join(BAR, 'options.json')
const SHOWN = 'shown.json'
const STYLES = join(frontend, 'src', 'index.css')
const SCOPE = '@fontsource-variable'
const KEPT_ON_FAILURE = [
  STYLES,
  join(frontend, 'package.json'),
  join(frontend, 'pnpm-lock.yaml'),
]
const LEAST_CONTRAST = 4.5
const LEAST_CHART_CONTRAST = 3
const TINTS = { light: 0.1, dark: 0.2 }
const STATUSES = ['success', 'warning']
const SIDEBAR_FROM: Record<string, string> = {
  sidebar: 'card',
  'sidebar-foreground': 'card-foreground',
  'sidebar-primary': 'primary',
  'sidebar-primary-foreground': 'primary-foreground',
  'sidebar-accent': 'accent',
  'sidebar-accent-foreground': 'accent-foreground',
  'sidebar-border': 'border',
  'sidebar-ring': 'ring',
}
const CHART_LIGHTNESS = {
  light: [0.62, 0.53, 0.44, 0.35, 0.26],
  dark: [0.92, 0.83, 0.74, 0.65, 0.57],
}
const CHART_CHROMA = 0.7
const CORNERS: Record<string, string> = {
  Soft: '0.625rem',
  Square: '0.125rem',
  Round: '1rem',
}
const MOTION_SIGN = 'motion-quick'
const MOTIONS: Record<
  string,
  { tokens: Record<string, string>; still: boolean }
> = {
  Calm: {
    tokens: {
      'motion-panel': '250ms',
      'ease-move': 'cubic-bezier(0.4, 0, 0, 1)',
      'press-move': '1px',
      'press-size': '1',
    },
    still: false,
  },
  Lively: {
    tokens: {
      'motion-panel': '400ms',
      'ease-move':
        'linear(0, 0.06 4%, 0.36 13%, 0.74 24%, 0.96 34%, 1.04 42%, 1.05 50%, 1.02 64%, 1 80%, 1)',
      'press-move': '0px',
      'press-size': '0.97',
    },
    still: false,
  },
  Still: {
    tokens: {
      'motion-panel': '0ms',
      'ease-move': 'cubic-bezier(0.4, 0, 0, 1)',
      'press-move': '0px',
      'press-size': '1',
    },
    still: true,
  },
}
const ROW_SPACE = 'row-space'
const ROWS: Record<string, string> = { Normal: '12px', Compact: '6px' }
const OTHER_CHOICES = [
  ...Object.keys(CORNERS),
  'Current',
  ...Object.keys(MOTIONS),
  'Current motion',
  ...Object.keys(ROWS),
  'Current rows',
]
const LESS_MOTION =
  /@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)(\s*,\s*all)?\s*\{/g
const NO_SLIDES = ['enter', 'exit']
  .flatMap((way) =>
    ['scale:1', 'translate-x:0', 'translate-y:0'].map(
      (part) => `--tw-${way}-${part}!important`,
    ),
  )
  .join(';')
const FALLBACK = 'sans-serif'
const LIGHT = /(?:^|[\s,}]):root\s*\{/g
const DARK = /(?:^|[\s,}])\.dark\s*\{/g
const THEME = /@theme\b[^{]*\{/g
const PLAIN_VALUE = /^(?!.*\bvar\()[\w#%.,/()\s+-]+$/
const FONT_IMPORT = /@import\s+["'](@fontsource[\w-]*\/[\w-]+)[^"']*["'];\n?/g
const ANY_IMPORT =
  /@import\s+(?:url\((?:"[^"]*"|'[^']*'|[^)]*)\)|"[^"]*"|'[^']*')[^;]*;\n?/g
const KEEP_AS_IT_IS = 'none'
const AS_SHOWN = 'shown'
const NETWORK_TROUBLE =
  /ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|EAI_AGAIN|fetch failed|META_FETCH_FAIL|network/i
const NO_SUCH_FONT = /ERR_PNPM_FETCH_404|Not Found - 404/
const MOST_SHOWN_LINES = 8
const USAGE = `Nothing to choose from yet. Give fonts, palettes, or both:
  make looks fonts="geist mona-sans host-grotesk" chars="₹"
Font names are the ones on https://fontsource.org, variable fonts only. For a script the font lacks, add a second one: geist+noto-sans-devanagari.
Palettes go in frontend/.looks/palettes.json, as {"Cobalt": {"light": {"background": "oklch(1 0 0)", ...}, "dark": {...}}}, with every colour in :root of src/index.css. The sidebar and chart colours may be left out: they are filled in from the main ones.`

type Mode = 'light' | 'dark'

const coloursSchema = z.record(z.string(), z.string())
const motionSchema = z.object({
  tokens: z.record(z.string(), z.string()),
  still: z.boolean(),
})
const optionsSchema = z.object({
  id: z.string().default(''),
  palettes: z.record(
    z.string(),
    z.object({ light: coloursSchema, dark: coloursSchema }),
  ),
  fonts: z.array(
    z.object({
      label: z.string(),
      packages: z.array(z.object({ name: z.string(), family: z.string() })),
    }),
  ),
  corners: z.record(z.string(), z.string()),
  motion: z.record(z.string(), motionSchema),
  rows: z.record(z.string(), z.string()),
})

const shownSchema = z.object({
  id: z.string(),
  shown: z.object({
    colour: z.string().optional(),
    font: z.string().optional(),
    corners: z.string().optional(),
    motion: z.string().optional(),
    rows: z.string().optional(),
    'light or dark': z.string(),
  }),
})

type Options = z.infer<typeof optionsSchema>
type Palette = Options['palettes'][string]
type Font = Options['fonts'][number]
type Motion = z.infer<typeof motionSchema>
type Reading = { name: string; under: string[]; text: string }

class Refusal extends Error {}

function say(line = ''): void {
  process.stdout.write(`${line}\n`)
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function commentsBlanked(css: string): string {
  return css.replaceAll(/\/\*[\s\S]*?\*\//g, (comment) =>
    ' '.repeat(comment.length),
  )
}

function insideMedia(code: string, at: number): boolean {
  const open: string[] = []
  let from = 0
  for (let index = 0; index < at; index += 1) {
    const letter = code[index]
    if (letter === '{') {
      open.push(code.slice(from, index).trim())
    } else if (letter === '}') {
      open.pop()
    }
    from = '{};'.includes(letter ?? '') ? index + 1 : from
  }
  return open.some((prelude) => prelude.startsWith('@media'))
}

function blocks(
  css: string,
  opener: RegExp,
  always = false,
): { start: number; end: number }[] {
  const code = commentsBlanked(css)
  return [...code.matchAll(opener)].flatMap((match) => {
    const start = match.index + match[0].length
    const end = code.indexOf('}', start)
    return always && insideMedia(code, start - 1)
      ? []
      : [{ start, end: end === -1 ? css.length : end }]
  })
}

function tokens(
  css: string,
  opener: RegExp,
  always = false,
): Map<string, string> {
  const found = new Map<string, string>()
  for (const { start, end } of blocks(css, opener, always)) {
    const body = commentsBlanked(css).slice(start, end)
    for (const [, name, value] of body.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)) {
      found.set(name ?? '', (value ?? '').trim())
    }
  }
  return found
}

function withToken(
  css: string,
  opener: RegExp,
  name: string,
  value: string,
  always = false,
): string {
  const declared = new RegExp(String.raw`(--${name}\s*:\s*)[^;]+;`)
  const code = commentsBlanked(css)
  const places = blocks(css, opener, always)
  for (const { start, end } of places) {
    const found = declared.exec(code.slice(start, end))
    if (found !== null) {
      const from = start + found.index
      const to = from + found[0].length
      return `${css.slice(0, from)}${found[1]}${value};${css.slice(to)}`
    }
  }
  const [place] = places
  if (place === undefined) {
    throw new Refusal(`src/index.css has no block to put --${name} in.`)
  }
  return `${css.slice(0, place.end).trimEnd()}\n    --${name}: ${value};\n${css.slice(place.end)}`
}

function wordsIn(text: string, separator: RegExp): string[] {
  return [
    ...new Set(
      text
        .split(separator)
        .map((word) => word.trim())
        .filter((word) => word !== ''),
    ),
  ]
}

function colourNames(css: string): string[] {
  const dark = tokens(css, DARK)
  return [...tokens(css, LIGHT).keys()].filter(
    (name) => dark.has(name) && PLAIN_VALUE.test(dark.get(name) ?? ''),
  )
}

function chartNames(): string[] {
  return CHART_LIGHTNESS.light.map((_, index) => `chart-${index + 1}`)
}

function mayBeLeftOut(name: string): boolean {
  return SIDEBAR_FROM[name] !== undefined || chartNames().includes(name)
}

function readPalettes(wanted: string[]): Record<string, Palette> {
  if (!existsSync(PALETTES)) {
    return {}
  }
  let parsed: unknown
  try {
    parsed = JSON.parse(readFileSync(PALETTES, 'utf8'))
  } catch {
    throw new Refusal('frontend/.looks/palettes.json is not valid JSON.')
  }
  if (!isRecord(parsed)) {
    throw new Refusal(
      'frontend/.looks/palettes.json must be an object, with one palette under each name.',
    )
  }
  const problems: string[] = []
  const palettes: Record<string, Palette> = {}
  for (const [name, given] of Object.entries(parsed)) {
    const palette: Palette = { light: {}, dark: {} }
    if (!/^[\w][\w -]*$/.test(name)) {
      problems.push(`${name}: name a palette with letters, digits and spaces.`)
      continue
    }
    if ([KEEP_AS_IT_IS, AS_SHOWN].includes(name.toLowerCase())) {
      problems.push(
        `${name}: pick another name, because make looks pick=${name.toLowerCase()} means something else.`,
      )
      continue
    }
    if (
      OTHER_CHOICES.some((other) => other.toLowerCase() === name.toLowerCase())
    ) {
      problems.push(
        `${name}: pick another name, because it is also a choice of corners, motion or rows.`,
      )
      continue
    }
    for (const mode of ['light', 'dark'] as const) {
      const values = isRecord(given) ? given[mode] : undefined
      const colours = isRecord(values) ? values : {}
      const missing = wanted.filter(
        (colour) => colours[colour] === undefined && !mayBeLeftOut(colour),
      )
      const unknown = Object.keys(colours).filter(
        (colour) => !wanted.includes(colour),
      )
      if (missing.length > 0) {
        problems.push(
          `${name} has no ${mode} value for ${missing.join(', ')}. Those would keep the old colour.`,
        )
      }
      if (unknown.length > 0) {
        problems.push(
          `${name} sets ${unknown.join(', ')} in ${mode}, which src/index.css does not have in both :root and .dark.`,
        )
      }
      for (const [colour, value] of Object.entries(colours)) {
        if (typeof value === 'string' && PLAIN_VALUE.test(value)) {
          palette[mode][colour] = value.trim()
        } else {
          problems.push(
            `${name}: ${mode} ${colour} must be a plain colour, such as "oklch(0.47 0.19 262)".`,
          )
        }
      }
      for (const [colour, source] of Object.entries(SIDEBAR_FROM)) {
        const value = palette[mode][source]
        if (
          wanted.includes(colour) &&
          colours[colour] === undefined &&
          value !== undefined
        ) {
          palette[mode][colour] = value
        }
      }
    }
    palettes[name] = palette
  }
  if (problems.length > 0) {
    throw new Refusal(problems.join('\n'))
  }
  return palettes
}

function readings(mode: Mode, colours: Record<string, string>): Reading[] {
  const colour = (name: string) => colours[name] ?? 'transparent'
  const background = colour('background')
  const pairs = Object.keys(colours)
    .filter((name) => name.endsWith('-foreground'))
    .map((name) => ({ text: name, on: name.replace(/-foreground$/, '') }))
    .filter(({ on }) => colours[on] !== undefined)
  const plain = [
    ...pairs,
    { text: 'foreground', on: 'background' },
    { text: 'muted-foreground', on: 'background' },
    { text: 'muted-foreground', on: 'card' },
    { text: 'primary', on: 'background' },
    { text: 'destructive', on: 'background' },
    { text: 'destructive', on: 'card' },
    ...(colours['sidebar'] === undefined
      ? []
      : [{ text: 'sidebar-foreground', on: 'sidebar' }]),
  ].map(({ text, on }) => ({
    name: `${text} on ${on}`,
    under: [background, colour(on)],
    text: colour(text),
  }))
  const tint = (name: string) =>
    `color-mix(in oklab, ${colour(name)} ${TINTS[mode] * 100}%, transparent)`
  const statuses = STATUSES.filter((name) => colours[name] !== undefined)
  return [
    ...plain,
    {
      name: 'destructive on its own tint, as in the destructive button',
      under: [background, tint('destructive')],
      text: colour('destructive'),
    },
    ...statuses.flatMap((name) =>
      ['background', 'card'].flatMap((on) => [
        {
          name: `${name} on ${on}`,
          under: [background, colour(on)],
          text: colour(name),
        },
        {
          name: `${name} on its own tint on ${on}, as in a badge`,
          under: [background, colour(on), tint(name)],
          text: colour(name),
        },
      ]),
    ),
  ]
}

function measure(page: Page, wanted: Reading[]): Promise<(number | null)[]> {
  return page.evaluate((list) => {
    const canvas = document.createElement('canvas')
    canvas.width = 1
    canvas.height = 1
    const paint = canvas.getContext('2d', { willReadFrequently: true })
    const luminance = (layers: string[]): number => {
      if (paint === null) {
        return Number.NaN
      }
      paint.clearRect(0, 0, 1, 1)
      for (const layer of layers) {
        paint.fillStyle = layer
        paint.fillRect(0, 0, 1, 1)
      }
      const [red = 0, green = 0, blue = 0] = [
        ...paint.getImageData(0, 0, 1, 1).data,
      ].map((channel) => {
        const share = channel / 255
        return share <= 0.04045
          ? share / 12.92
          : ((share + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    }
    return list.map(({ under, text }) => {
      if (![...under, text].every((value) => CSS.supports('color', value))) {
        return null
      }
      const [low = 0, high = 0] = [
        luminance(under),
        luminance([...under, text]),
      ].toSorted((a, b) => a - b)
      return (high + 0.05) / (low + 0.05)
    })
  }, wanted)
}

async function paletteProblems(
  page: Page,
  palettes: Record<string, Palette>,
): Promise<string[]> {
  const wanted = Object.entries(palettes).flatMap(([name, palette]) =>
    (['light', 'dark'] as const).flatMap((mode) =>
      readings(mode, palette[mode]).map((reading) => ({
        under: reading.under,
        text: reading.text,
        name: `${name}, ${mode}: ${reading.name}`,
      })),
    ),
  )
  const ratios = await measure(page, wanted)
  return wanted.flatMap(({ name }, index) => {
    const ratio = ratios[index] ?? null
    if (ratio === null) {
      return [`${name} uses a colour the browser does not know.`]
    }
    return ratio >= LEAST_CONTRAST
      ? []
      : [
          `${name} is hard to read, ${ratio.toFixed(1)} to 1. It needs ${LEAST_CONTRAST} to 1.`,
        ]
  })
}

function chartsFrom(
  page: Page,
  primary: string,
  lightness: number[],
): Promise<string[] | null> {
  return page.evaluate(
    ({ colour, steps, chroma }) => {
      if (!CSS.supports('color', colour)) {
        return null
      }
      const sample = document.body.appendChild(document.createElement('i'))
      const found = steps.map((step) => {
        sample.style.color = `oklch(from ${colour} ${step} calc(c * ${chroma}) h)`
        return getComputedStyle(sample).color.replaceAll(
          /\d+\.\d{4,}/g,
          (long) => String(Number(Number(long).toFixed(3))),
        )
      })
      sample.remove()
      return found
    },
    { colour: primary, steps: lightness, chroma: CHART_CHROMA },
  )
}

async function fillChartsIn(
  page: Page,
  name: string,
  mode: Mode,
  colours: Record<string, string>,
  open: string[],
): Promise<string[]> {
  if (open.length === 0) {
    return []
  }
  const { primary = '', background = '', card = '' } = colours
  const values = await chartsFrom(page, primary, CHART_LIGHTNESS[mode])
  if (values === null) {
    return []
  }
  for (const chart of open) {
    colours[chart] = values[chartNames().indexOf(chart)] ?? primary
  }
  const seen = open.flatMap((chart) =>
    Object.entries({ background, card }).map(([on, under]) => ({
      name: `${name}, ${mode}: ${chart}, filled in from primary, on ${on}`,
      under: [background, under],
      text: colours[chart] ?? primary,
    })),
  )
  const ratios = await measure(page, seen)
  return seen.flatMap((reading, index) => {
    const ratio = ratios[index] ?? null
    return ratio === null || ratio >= LEAST_CHART_CONTRAST
      ? []
      : [
          `${reading.name} is hard to see, ${ratio.toFixed(1)} to 1. It needs ${LEAST_CHART_CONTRAST} to 1. Give this palette its own chart colours.`,
        ]
  })
}

async function fillCharts(
  page: Page,
  palettes: Record<string, Palette>,
  wanted: string[],
): Promise<string[]> {
  const found = await Promise.all(
    Object.entries(palettes).flatMap(([name, palette]) =>
      (['light', 'dark'] as const).map((mode) => {
        const open = chartNames().filter(
          (chart) =>
            wanted.includes(chart) && palette[mode][chart] === undefined,
        )
        return fillChartsIn(page, name, mode, palette[mode], open)
      }),
    ),
  )
  return found.flat()
}

function pnpm(folder: string, ...words: string[]): string | undefined {
  const done = spawnSync(
    'pnpm',
    ['--dir', folder, '--config.fetch-retries=0', ...words],
    { encoding: 'utf8', env: { ...process.env, CI: '1' } },
  )
  if (done.error === undefined && done.status === 0) {
    return undefined
  }
  return `${done.stdout ?? ''}\n${done.stderr ?? ''}\n${done.error?.message ?? ''}`
}

function whyNoFonts(output: string): string {
  if (NO_SUCH_FONT.test(output)) {
    const missing = new RegExp(String.raw`${SCOPE}(?:/|%2[Ff])([\w-]+)`).exec(
      output,
    )?.[1]
    return `Fontsource has no variable font called '${missing ?? 'that'}'. Look the name up on https://fontsource.org and pick one marked variable.`
  }
  if (NETWORK_TROUBLE.test(output)) {
    return 'Could not reach the package registry to get the fonts. Check the network connection and run the command again.'
  }
  return output
    .split('\n')
    .filter((line) => line.trim() !== '')
    .slice(-MOST_SHOWN_LINES)
    .join('\n')
}

function familyOf(folder: string, name: string): string {
  const css = readFileSync(join(folder, 'node_modules', name, 'index.css'))
  const family = /font-family:\s*['"]?([^'";]+)/.exec(css.toString())?.[1]
  if (family === undefined) {
    throw new Refusal(`${name} has no font in its index.css. Pick another.`)
  }
  return family.trim()
}

function downloadFonts(asked: string): Font[] {
  const wanted = wordsIn(asked, /[\s,]+/).map((group) => wordsIn(group, /\+/))
  const names = [...new Set(wanted.flat())]
  const odd = names.filter((name) => !/^[a-z0-9][a-z0-9-]*$/.test(name))
  if (odd.length > 0) {
    throw new Refusal(
      `Write font names as Fontsource does, such as mona-sans: ${odd.join(', ')}`,
    )
  }
  if (names.length === 0) {
    return []
  }
  mkdirSync(DOWNLOADS, { recursive: true })
  writeFileSync(join(DOWNLOADS, 'package.json'), '{ "private": true }\n')
  copyFileSync(
    join(frontend, 'pnpm-workspace.yaml'),
    join(DOWNLOADS, 'pnpm-workspace.yaml'),
  )
  const packages = names.map((name) => `${SCOPE}/${name}`)
  const trouble = pnpm(DOWNLOADS, 'add', '--ignore-scripts', ...packages)
  if (trouble !== undefined) {
    throw new Refusal(whyNoFonts(trouble))
  }
  return wanted.map((group) => {
    const parts = group.map((name) => ({
      name: `${SCOPE}/${name}`,
      family: familyOf(DOWNLOADS, `${SCOPE}/${name}`),
    }))
    return {
      label: parts
        .map(({ family }) => family.replace(/ Variable$/, ''))
        .join(' + '),
      packages: parts,
    }
  })
}

function fontRules(name: string, address: (file: string) => string): string {
  const folder = join(DOWNLOADS, 'node_modules', name)
  return readFileSync(join(folder, 'index.css'), 'utf8').replaceAll(
    /url\(['"]?\.\/files\/([^)'"]+)['"]?\)/g,
    (_, file: string) => `url(${address(join(folder, 'files', file))})`,
  )
}

function asData(path: string): string {
  return `data:font/woff2;base64,${readFileSync(path).toString('base64')}`
}

function stack(font: Font): string {
  return [...font.packages.map(({ family }) => `'${family}'`), FALLBACK].join(
    ', ',
  )
}

async function missingCharacters(
  page: Page,
  font: Font,
  needed: string[],
): Promise<string[]> {
  await page.evaluate(
    ({ family, characters }) => {
      document.body.replaceChildren(
        ...characters.map((character) => {
          const line = document.createElement('p')
          line.style.fontFamily = family
          line.textContent = character
          return line
        }),
      )
      document.body.getBoundingClientRect()
    },
    { family: stack(font), characters: needed },
  )
  await page.evaluate(async () => {
    await document.fonts.ready
    await new Promise((done) => {
      requestAnimationFrame(() => requestAnimationFrame(done))
    })
  })
  const browser = await page.context().newCDPSession(page)
  await browser.send('DOM.enable')
  await browser.send('CSS.enable')
  const { root } = await browser.send('DOM.getDocument')
  const { nodeIds } = await browser.send('DOM.querySelectorAll', {
    nodeId: root.nodeId,
    selector: 'p',
  })
  const drawn = await Promise.all(
    nodeIds.map((nodeId) =>
      browser.send('CSS.getPlatformFontsForNode', { nodeId }),
    ),
  )
  await browser.detach()
  return needed.filter((_, index) => {
    const fonts = drawn[index]?.fonts ?? []
    return fonts.length === 0 || !fonts.every((used) => used.isCustomFont)
  })
}

function numbersLineUp(page: Page, font: Font): Promise<boolean> {
  return page.evaluate(async (family) => {
    const digits = Array.from({ length: 10 }, (_, digit) => String(digit))
    await document.fonts.load(`200px ${family}`, digits.join(''))
    const widths = digits.map((digit) => {
      const text = document.createElement('span')
      text.style.cssText = `position:absolute;font:400 200px ${family};font-variant-numeric:tabular-nums`
      text.textContent = digit.repeat(4)
      document.body.append(text)
      const { width } = text.getBoundingClientRect()
      text.remove()
      return width
    })
    return Math.max(...widths) - Math.min(...widths) < 0.5
  }, stack(font))
}

function lettersIn(text: string): string[] {
  const letters = Array.from(
    new Intl.Segmenter().segment(text),
    ({ segment }) => segment,
  )
  return [...new Set(letters.filter((letter) => /\S/.test(letter)))]
}

async function problemsWith(
  browser: Browser,
  font: Font,
  needed: string[],
): Promise<string[]> {
  const page = await browser.newPage()
  const rules = font.packages.map(({ name }) => fontRules(name, asData))
  await page.setContent(`<style>${rules.join('\n')}</style>`)
  const missing = await missingCharacters(page, font, needed)
  const aligned = await numbersLineUp(page, font)
  await page.close()
  return [
    ...(missing.length === 0
      ? []
      : [
          `${font.label} cannot write ${missing.join(' ')}. Pick another font, or add one that can: geist+noto-sans-devanagari.`,
        ]),
    ...(aligned
      ? []
      : [
          `${font.label} has numbers of different widths, so columns in a table do not line up. Pick another font.`,
        ]),
  ]
}

async function fontProblems(
  browser: Browser,
  fonts: Font[],
  characters: string,
): Promise<string[]> {
  const needed = lettersIn(`Aa0${characters}`)
  const found = await Promise.all(
    fonts.map((font) => problemsWith(browser, font, needed)),
  )
  return found.flat()
}

function bar(id: string, groups: Record<string, string[]>): void {
  const page = document.documentElement
  const kept = new URLSearchParams(document.currentScript?.dataset['shown'])
  const shown: Record<string, string> = {}
  let telling = Promise.resolve()
  const tell = () => {
    telling = telling
      .then(() =>
        fetch('/@looks/shown', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id, shown }),
        }),
      )
      .then(({ status }) => {
        if (status === 409) {
          location.reload()
        }
        return undefined
      })
      .catch(() => undefined)
  }
  const host = document.createElement('div')
  const inside = host.attachShadow({ mode: 'open' })
  const style = document.createElement('style')
  style.textContent = `
    :host { position: fixed; z-index: 2147483647; inset: auto 0 16px; display: flex; justify-content: center; pointer-events: none }
    div { display: flex; flex-wrap: wrap; gap: 6px; max-width: calc(100vw - 32px); box-sizing: border-box; padding: 8px; border-radius: 10px; background: #1d2126; pointer-events: auto }
    select { appearance: auto; border: 0; border-radius: 6px; padding: 7px 8px; background: #343b45; color: #fff; font: 14px system-ui, sans-serif }
    select:focus-visible { outline: 2px solid #fff; outline-offset: 1px }`
  const row = document.createElement('div')
  row.setAttribute('role', 'group')
  row.setAttribute('aria-label', 'Choose a look')
  const show = (group: string, value: string) => {
    if (group === 'light or dark') {
      page.classList.toggle('dark', value === 'Dark')
    } else {
      page.dataset[group] = value
    }
    sessionStorage.setItem(`look ${group}`, value)
    shown[group] = value
  }
  for (const [group, values] of Object.entries(groups)) {
    const choice = document.createElement('select')
    choice.setAttribute('aria-label', group)
    choice.append(...values.map((value) => new Option(value)))
    choice.value =
      [sessionStorage.getItem(`look ${group}`), kept.get(group)].find(
        (value) => value !== null && values.includes(value),
      ) ??
      values[0] ??
      ''
    choice.addEventListener('change', () => {
      show(group, choice.value)
      tell()
    })
    show(group, choice.value)
    row.append(choice)
  }
  inside.append(style, row)
  document.body.append(host)
  if (kept.size === 0) {
    tell()
  }
  window.addEventListener('focus', tell)
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      tell()
    }
  })
}

function declarations(colours: Record<string, string>): string {
  return Object.entries(colours)
    .map(([name, value]) => `--${name}:${value}`)
    .join(';')
}

function writeBar({
  id,
  palettes,
  fonts,
  corners,
  motion,
  rows,
}: Options): void {
  rmSync(NEW_BAR, { recursive: true, force: true })
  mkdirSync(NEW_BAR, { recursive: true })
  const rules = ['body{padding-bottom:72px}']
  for (const name of new Set(
    fonts.flatMap(({ packages }) => packages.map((part) => part.name)),
  )) {
    rules.push(
      fontRules(name, (path) => {
        const file = path.split('/').at(-1) ?? ''
        copyFileSync(path, join(NEW_BAR, file))
        return `/@looks/${file}`
      }),
    )
  }
  for (const font of fonts) {
    const chosen = `html[data-font='${font.label}'] body`
    rules.push(
      `${chosen},${chosen} *:not(code,pre,kbd,samp,code *,pre *){font-family:${stack(font)} !important}`,
    )
  }
  for (const [name, { light, dark }] of Object.entries(palettes)) {
    rules.push(
      `html[data-colour='${name}']{${declarations(light)}}`,
      `html.dark[data-colour='${name}']{${declarations(dark)}}`,
    )
  }
  for (const [name, radius] of Object.entries(corners)) {
    rules.push(`html[data-corners='${name}']{--radius:${radius}}`)
  }
  for (const [name, { tokens: values, still }] of Object.entries(motion)) {
    const chosen = `html[data-motion='${name}']`
    rules.push(
      `@media (prefers-reduced-motion: no-preference){${chosen}{${declarations(values)}}}`,
      ...(still ? [`${chosen} *{${NO_SLIDES}}`] : []),
    )
  }
  for (const [name, space] of Object.entries(rows)) {
    rules.push(`html[data-rows='${name}']{--${ROW_SPACE}:${space}}`)
  }
  const groups = Object.fromEntries(
    Object.entries({
      colour: Object.keys(palettes),
      font: fonts.map(({ label }) => label),
      corners: Object.keys(corners),
      motion: Object.keys(motion),
      rows: Object.keys(rows),
      'light or dark': ['Light', 'Dark'],
    }).filter(([, values]) => values.length > 0),
  )
  writeFileSync(join(NEW_BAR, 'looks.css'), `${rules.join('\n')}\n`)
  writeFileSync(
    join(NEW_BAR, 'bar.js'),
    `(${bar.toString()})(${JSON.stringify(id)}, ${JSON.stringify(groups)})\n`,
  )
  writeFileSync(
    join(NEW_BAR, 'groups.json'),
    `${JSON.stringify({ id, groups }, null, 2)}\n`,
  )
  writeFileSync(
    join(NEW_BAR, 'options.json'),
    `${JSON.stringify({ id, palettes, fonts, corners, motion, rows }, null, 2)}\n`,
  )
  if (existsSync(join(BAR, SHOWN))) {
    copyFileSync(join(BAR, SHOWN), join(NEW_BAR, SHOWN))
  }
  rmSync(BAR, { recursive: true, force: true })
  renameSync(NEW_BAR, BAR)
}

function described(options: Options): string[] {
  return [
    ['Colours', Object.keys(options.palettes)] as const,
    ['Fonts', options.fonts.map(({ label }) => label)] as const,
    ['Corners', Object.keys(options.corners)] as const,
    ['Motion', Object.keys(options.motion)] as const,
    ['Rows', Object.keys(options.rows)] as const,
  ]
    .filter(([, names]) => names.length > 0)
    .map(([title, names]) => `  ${title}: ${names.join(', ')}`)
}

function offeredCorners(): Record<string, string> {
  const now = tokens(readFileSync(STYLES, 'utf8'), LIGHT).get('radius')
  return now === undefined || Object.values(CORNERS).includes(now)
    ? CORNERS
    : { Current: now, ...CORNERS }
}

function sameValue(one: string | undefined, two: string): boolean {
  return one?.replaceAll(/\s+/g, ' ') === two.replaceAll(/\s+/g, ' ')
}

function offeredMotion(css: string): Record<string, Motion> {
  const now = tokens(css, LIGHT, true)
  if (!now.has(MOTION_SIGN)) {
    return {}
  }
  const still = [...commentsBlanked(css).matchAll(LESS_MOTION)].some(
    ([, everyone]) => everyone !== undefined,
  )
  const found = Object.entries(MOTIONS).find(
    ([, motion]) =>
      motion.still === still &&
      Object.entries(motion.tokens).every(([name, value]) =>
        sameValue(now.get(name), value),
      ),
  )
  if (found !== undefined) {
    return { [found[0]]: found[1], ...MOTIONS }
  }
  const names = new Set(
    Object.values(MOTIONS).flatMap((motion) => Object.keys(motion.tokens)),
  )
  const values = [...names].flatMap((name) => {
    const value = now.get(name)
    return value === undefined ? [] : [[name, value] as const]
  })
  return {
    'Current motion': { tokens: Object.fromEntries(values), still },
    ...MOTIONS,
  }
}

function offeredRows(css: string): Record<string, string> {
  const now = tokens(css, LIGHT, true).get(ROW_SPACE)
  if (now === undefined) {
    return {}
  }
  const found = Object.keys(ROWS).find((name) => ROWS[name] === now)
  return found === undefined
    ? { 'Current rows': now, ...ROWS }
    : { [found]: now, ...ROWS }
}

function withStill(css: string, still: boolean): string {
  const found = [...commentsBlanked(css).matchAll(LESS_MOTION)]
  if (found.length === 0 && still) {
    throw new Refusal(
      'src/index.css has no @media (prefers-reduced-motion: reduce) block. Still gives everyone what that block gives those who ask for less motion, so put it back first.',
    )
  }
  return found.toReversed().reduce((next, match) => {
    const line = `@media (prefers-reduced-motion: reduce)${still ? ', all' : ''} {`
    return `${next.slice(0, match.index)}${line}${next.slice(match.index + match[0].length)}`
  }, css)
}

async function prepare(asked: string, characters: string): Promise<void> {
  if (asked.trim() === '' && !existsSync(PALETTES)) {
    throw new Refusal(USAGE)
  }
  const css = readFileSync(STYLES, 'utf8')
  const wanted = colourNames(css)
  const palettes = readPalettes(wanted)
  try {
    const fonts = downloadFonts(asked)
    const browser = await chromium.launch()
    try {
      const page = await browser.newPage()
      const problems = [
        ...(await fillCharts(page, palettes, wanted)),
        ...(await paletteProblems(page, palettes)),
        ...(await fontProblems(browser, fonts, characters)),
      ]
      if (problems.length > 0) {
        throw new Refusal(problems.join('\n'))
      }
    } finally {
      await browser.close()
    }
    const choices = {
      palettes,
      fonts,
      corners: offeredCorners(),
      motion: offeredMotion(css),
      rows: offeredRows(css),
    }
    const id = createHash('sha256')
      .update(JSON.stringify(choices))
      .digest('hex')
    const options = { id, ...choices }
    writeBar(options)
    say('The bar at the bottom of the app now switches between:')
    described(options).forEach((line) => say(line))
    say()
    say('Next:')
    say(
      '  1. Run `make dev`, or `make dev-web` when there is no database. Reload the page if it was open.',
    )
    say(
      '  2. Ask the user to look at /design and at a real page, in light and dark, and to choose in the bar.',
    )
    say(
      '  3. When they like what they see, run make looks pick=shown. It keeps the look on their screen.',
    )
    say(
      `     To name the look instead, run make looks pick="${[Object.keys(palettes)[0], fonts[0]?.label, Object.keys(options.corners)[0], Object.keys(options.motion)[0], Object.keys(options.rows)[0]].filter((name) => name !== undefined).join(', ')}". To keep the look as it is, run make looks pick=none.`,
    )
  } finally {
    rmSync(DOWNLOADS, { recursive: true, force: true })
  }
}

function readOptions(): Options {
  if (!existsSync(OPTIONS)) {
    throw new Refusal(
      'There is nothing to pick from. Run make looks with fonts or palettes first.',
    )
  }
  return optionsSchema.parse(JSON.parse(readFileSync(OPTIONS, 'utf8')))
}

function choose(options: Options, asked: string) {
  const known = new Map<string, { group: string; name: string }>()
  for (const [group, names] of Object.entries({
    colour: Object.keys(options.palettes),
    font: options.fonts.map(({ label }) => label),
    corners: Object.keys(options.corners),
    motion: Object.keys(options.motion),
    rows: Object.keys(options.rows),
  })) {
    names.forEach((name) => known.set(name.toLowerCase(), { group, name }))
  }
  const chosen = new Map<string, string>()
  for (const word of wordsIn(asked, /,/)) {
    const found = known.get(word.toLowerCase())
    if (found === undefined) {
      throw new Refusal(
        [`'${word}' is not one of the choices:`, ...described(options)].join(
          '\n',
        ),
      )
    }
    if (chosen.has(found.group)) {
      throw new Refusal(
        `${chosen.get(found.group)} and ${found.name} are both for ${found.group}. Pick one.`,
      )
    }
    chosen.set(found.group, found.name)
  }
  const open = [
    ...new Set([...known.values()].map(({ group }) => group)),
  ].filter((group) => !chosen.has(group))
  if (open.length > 0) {
    throw new Refusal(
      [`Also name the ${open.join(' and the ')}:`, ...described(options)].join(
        '\n',
      ),
    )
  }
  return {
    colour: chosen.get('colour'),
    font: options.fonts.find(({ label }) => label === chosen.get('font')),
    corners: chosen.get('corners'),
    motion: chosen.get('motion'),
    rows: chosen.get('rows'),
  }
}

function savedLook(): z.infer<typeof shownSchema> | undefined {
  try {
    return shownSchema.parse(JSON.parse(readFileSync(join(BAR, SHOWN), 'utf8')))
  } catch {
    return undefined
  }
}

function notOffered(offered: Record<string, unknown>, name?: string): boolean {
  return name === undefined
    ? Object.keys(offered).length > 0
    : offered[name] === undefined
}

function lookOnScreen(options: Options) {
  const saved = savedLook()
  if (saved === undefined) {
    throw new Refusal(
      'No page has shown the bar yet, so it is not known which look the user sees. Start `make dev`, ask them to open the app and choose in the bar, then run make looks pick=shown again. Or name the look, as in make looks pick="Cobalt, Mona Sans, Square, Calm, Normal".',
    )
  }
  const {
    colour,
    font: label,
    corners,
    motion,
    rows,
    'light or dark': mode,
  } = saved.shown
  const font = options.fonts.find((offered) => offered.label === label)
  if (
    saved.id !== options.id ||
    (colour === undefined) !== (Object.keys(options.palettes).length === 0) ||
    (colour !== undefined && options.palettes[colour] === undefined) ||
    (font === undefined) !== (options.fonts.length === 0) ||
    options.corners[corners ?? ''] === undefined ||
    notOffered(options.motion, motion) ||
    notOffered(options.rows, rows)
  ) {
    throw new Refusal(
      'The choices have changed since the page last showed a look. Ask the user to reload the page, look again and choose, then run make looks pick=shown again.',
    )
  }
  return { colour, font, corners, motion, rows, mode }
}

function listedPackages(): Set<string> {
  const manifest: unknown = JSON.parse(
    readFileSync(join(frontend, 'package.json'), 'utf8'),
  )
  const listed = isRecord(manifest) ? manifest['dependencies'] : undefined
  return new Set(isRecord(listed) ? Object.keys(listed) : [])
}

function withFont(css: string, font: Font): string {
  const wanted = font.packages.map(({ name }) => name)
  const theme = tokens(css, THEME)
  const before = `${theme.get('font-sans')} ${theme.get('font-heading')}`
  const sans = withToken(css, THEME, 'font-sans', stack(font))
  const next = theme.has('font-heading')
    ? withToken(sans, THEME, 'font-heading', 'var(--font-sans)')
    : sans
  const elsewhere = next.replaceAll(FONT_IMPORT, '')
  const imported = [...css.matchAll(FONT_IMPORT)].map(([, name]) => name ?? '')
  const stale = imported.filter((name) => {
    const family = familyOf(frontend, name)
    return (
      !wanted.includes(name) &&
      before.includes(family) &&
      !elsewhere.includes(family)
    )
  })
  const listed = listedPackages()
  const added = wanted.filter((name) => !listed.has(name))
  if (added.length > 0) {
    const trouble = pnpm(frontend, 'add', '--prefer-offline', ...added)
    if (trouble !== undefined) {
      throw new Refusal(whyNoFonts(trouble))
    }
  }
  const removed = stale.filter((name) => listed.has(name))
  if (removed.length > 0) {
    const trouble = pnpm(frontend, 'remove', ...removed)
    if (trouble !== undefined) {
      throw new Refusal(whyNoFonts(trouble))
    }
  }
  const kept = next.replaceAll(FONT_IMPORT, (line, name: string) =>
    stale.includes(name) ? '' : line,
  )
  const lines = wanted
    .filter((name) => !imported.includes(name))
    .map((name) => `@import "${name}";\n`)
    .join('')
  const last = [...commentsBlanked(kept).matchAll(ANY_IMPORT)].at(-1)
  const at = last === undefined ? 0 : last.index + last[0].length
  return kept.slice(0, at) + lines + kept.slice(at)
}

function pick(asked: string): void {
  if (asked.trim().toLowerCase() === KEEP_AS_IT_IS) {
    rmSync(LOOKS, { recursive: true, force: true })
    say('The look stays as it was. The bar and its options are gone.')
    return
  }
  const options = readOptions()
  const onScreen =
    asked.trim().toLowerCase() === AS_SHOWN ? lookOnScreen(options) : undefined
  const { colour, font, corners, motion, rows } =
    onScreen ?? choose(options, asked)
  const moving = motion === undefined ? undefined : options.motion[motion]
  const before = KEPT_ON_FAILURE.map((path) => ({
    path,
    body: readFileSync(path),
  }))
  try {
    let css = readFileSync(STYLES, 'utf8')
    const palette = colour === undefined ? undefined : options.palettes[colour]
    for (const [name, value] of Object.entries(palette?.light ?? {})) {
      css = withToken(css, LIGHT, name, value)
    }
    for (const [name, value] of Object.entries(palette?.dark ?? {})) {
      css = withToken(css, DARK, name, value)
    }
    if (corners !== undefined) {
      css = withToken(css, LIGHT, 'radius', options.corners[corners] ?? '')
    }
    for (const [name, value] of Object.entries(moving?.tokens ?? {})) {
      css = withToken(css, LIGHT, name, value, true)
    }
    if (moving !== undefined) {
      css = withStill(css, moving.still)
    }
    if (rows !== undefined) {
      css = withToken(css, LIGHT, ROW_SPACE, options.rows[rows] ?? '', true)
    }
    if (font !== undefined) {
      css = withFont(css, font)
    }
    writeFileSync(STYLES, css)
  } catch (problem) {
    before.forEach(({ path, body }) => writeFileSync(path, body))
    throw problem
  }
  rmSync(LOOKS, { recursive: true, force: true })
  const chosen = { colours: colour, font: font?.label, corners, motion, rows }
  say('Written to src/index.css. The bar and the other options are gone.')
  for (const [group, name] of Object.entries(chosen)) {
    say(`  ${group}: ${name ?? 'not offered, so it stays as it was'}`)
  }
  if (onScreen !== undefined) {
    say(
      `  seen in: ${onScreen.mode}. The light and the dark colours are both written.`,
    )
  }
  if (moving !== undefined && !moving.still) {
    say('  Anyone whose computer asks for less motion still gets Still.')
  }
  say()
  say('Next:')
  say(
    '  1. Tune each component in src/components/ui to match: height, padding, shadow, and the hover, focus, disabled and invalid states.',
  )
  say(
    '  2. Run `make check name=browser-tests` and open the pictures of the guide.',
  )
}

async function main(): Promise<void> {
  const { values } = parseArgs({
    options: {
      fonts: { type: 'string', default: '' },
      chars: { type: 'string', default: '' },
      pick: { type: 'string', default: '' },
    },
  })
  if (values.pick.trim() === '') {
    await prepare(values.fonts, values.chars)
  } else {
    pick(values.pick)
  }
}

try {
  await main()
} catch (problem) {
  const text = problem instanceof Error ? problem.message : String(problem)
  say(
    /Executable doesn't exist/.test(text)
      ? 'The browser that measures colours and fonts is not installed. Run `make setup` first.'
      : text,
  )
  say('Nothing was changed.')
  process.exitCode = problem instanceof Refusal ? 2 : 1
}
