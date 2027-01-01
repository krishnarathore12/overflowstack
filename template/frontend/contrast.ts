import type { Page } from '@playwright/test'

export const LEAST_CONTRAST = 4.5
export const LEAST_SEEN_CONTRAST = 3
const TINTS = { light: 0.1, dark: 0.2 }
const STATUSES = ['success', 'warning']
const SEEN_ON = ['background', 'card', 'popover']

export type Mode = 'light' | 'dark'
export type Reading = { name: string; under: string[]; text: string }

export function readings(
  mode: Mode,
  colours: Record<string, string>,
): Reading[] {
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

export function measure(
  page: Page,
  wanted: Reading[],
): Promise<(number | null)[]> {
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

function seenOn(
  colours: Record<string, string>,
  names: string[],
  surfaces: string[],
): Reading[] {
  const background = colours['background'] ?? 'transparent'
  return names.flatMap((name) => {
    const text = colours[name]
    return text === undefined
      ? []
      : surfaces
          .filter((on) => colours[on] !== undefined)
          .map((on) => ({
            name: `${name} on ${on}`,
            under: [background, colours[on] ?? background],
            text,
          }))
  })
}

export function ringReadings(colours: Record<string, string>): Reading[] {
  return seenOn(colours, ['ring'], SEEN_ON)
}

export function chartReadings(colours: Record<string, string>): Reading[] {
  const charts = Object.keys(colours).filter((name) => /^chart-\d+$/.test(name))
  return seenOn(colours, charts, SEEN_ON.slice(0, 2))
}

export async function contrastProblems(
  page: Page,
  wanted: Reading[],
  least = LEAST_CONTRAST,
): Promise<string[]> {
  const ratios = await measure(page, wanted)
  const hard = least === LEAST_CONTRAST ? 'hard to read' : 'hard to see'
  return wanted.flatMap(({ name }, index) => {
    const ratio = ratios[index] ?? null
    if (ratio === null) {
      return [`${name} uses a colour the browser does not know.`]
    }
    return ratio >= least
      ? []
      : [
          `${name} is ${hard}, ${ratio.toFixed(1)} to 1. It needs ${least} to 1.`,
        ]
  })
}
