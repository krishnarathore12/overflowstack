import { expect, type Page } from '@playwright/test'
import { z } from 'zod'

import { test } from './browser-test.ts'
import {
  chartReadings,
  contrastProblems,
  LEAST_SEEN_CONTRAST,
  type Mode,
  type Reading,
  readings,
  ringReadings,
} from './contrast.ts'
import { expectCleanDesign, expectNothingJumps } from './design-scan.ts'

const desktop = { name: 'a desktop', width: 1280, height: 800 }
const phone = { name: 'a phone', width: 390, height: 844 }
const sizes = [desktop, phone]
const themes = ['light', 'dark']
const menusOpenIn = [
  { size: desktop, theme: 'light', motion: 'reduce' },
  { size: phone, theme: 'dark', motion: 'no-preference' },
] as const
const mostTabs = 400
const pageTimeoutMs = 30_000
const openTimeoutMs = 10_000
const defaultControls = [
  '[data-slot="button"][data-size="default"]',
  '[data-slot="input"]',
  '[data-slot="select-trigger"]:is([data-size="default"], :not([data-size]))',
].join(', ')
const openers = [
  'main [aria-haspopup]:not([aria-haspopup="false"]):enabled',
  'main [role="combobox"]:enabled',
].join(', ')
const opened = [
  '[role="dialog"]',
  '[role="alertdialog"]',
  '[role="menu"]',
  '[role="listbox"]',
].join(', ')

async function openGuide(page: Page, theme: string): Promise<void> {
  await page.route(
    ({ pathname }) => pathname.startsWith('/api/'),
    (route) => route.abort(),
  )
  await page.goto('/design')
  await expect(
    page.getByRole('heading', { name: 'Design system', level: 1 }),
  ).toBeVisible()
  if (theme === 'dark') {
    await page.addStyleTag({ content: '* { transition: none !important }' })
    await page.evaluate(() => {
      document.documentElement.classList.add('dark')
    })
  }
  await page.evaluate(() => {
    for (const animation of document.getAnimations()) {
      if (animation.effect?.getTiming().iterations !== Infinity) {
        animation.finish()
      }
    }
  })
}

function hasOwnMotion(page: Page): Promise<boolean> {
  return page.evaluate(
    () =>
      getComputedStyle(document.documentElement)
        .getPropertyValue('--motion-quick')
        .trim() !== '',
  )
}

function coloursIn(page: Page, mode: Mode): Promise<Record<string, string>> {
  return page.evaluate((dark) => {
    const root = document.documentElement
    const declared = new Map<string, string>()
    const visit = (rules: CSSRuleList) => {
      for (const rule of rules) {
        if (
          rule instanceof CSSStyleRule &&
          [':root', '.dark'].includes(rule.selectorText.trim())
        ) {
          for (const name of rule.style) {
            declared.set(name, rule.style.getPropertyValue(name))
          }
        }
        if (rule instanceof CSSGroupingRule || rule instanceof CSSStyleRule) {
          visit(rule.cssRules)
        }
      }
    }
    for (const sheet of document.styleSheets) {
      visit(sheet.cssRules)
    }
    const had = root.classList.contains('dark')
    root.classList.toggle('dark', dark)
    const style = getComputedStyle(root)
    const colours: Record<string, string> = {}
    for (const [name, value] of declared) {
      const shown = style.getPropertyValue(name).trim()
      if (
        name.startsWith('--') &&
        !value.includes('var(') &&
        CSS.supports('color', shown)
      ) {
        colours[name.slice(2)] = shown
      }
    }
    root.classList.toggle('dark', had)
    return colours
  }, mode === 'dark')
}

async function colourProblemsIn(page: Page, mode: Mode): Promise<string[]> {
  const colours = await coloursIn(page, mode)
  const named = (list: Reading[]) =>
    list.map(({ name, under, text }) => ({
      name: `${mode}: ${name}`,
      under,
      text,
    }))
  const text = await contrastProblems(page, named(readings(mode, colours)))
  const seen = await contrastProblems(
    page,
    named([...ringReadings(colours), ...chartReadings(colours)]),
    LEAST_SEEN_CONTRAST,
  )
  return text.concat(seen)
}

async function colourProblems(page: Page): Promise<string[]> {
  const found = await Promise.all(
    (['light', 'dark'] as const).map((mode) => colourProblemsIn(page, mode)),
  )
  return found.flat()
}

function focusedNow(page: Page) {
  return page.evaluate(() => {
    const element = document.activeElement
    if (element === null || element === document.body) {
      return null
    }
    let outlined = false
    for (
      let node: Element | null = element;
      node !== null && node !== document.body && !outlined;
      node = node.parentElement
    ) {
      const style = getComputedStyle(node)
      outlined =
        style.outlineStyle !== 'none' &&
        Number.parseFloat(style.outlineWidth) >= 1 &&
        style.outlineColor !== 'rgba(0, 0, 0, 0)'
    }
    const name =
      element.getAttribute('aria-label') ??
      (element.textContent ?? '').trim().slice(0, 40)
    return {
      key: [...document.querySelectorAll('*')].indexOf(element),
      name: `${element.localName} "${name || element.id}"`,
      outlined,
    }
  })
}

async function withoutOutline(
  page: Page,
  seen = new Set<number>(),
): Promise<string[]> {
  await page.keyboard.press('Tab')
  const focused = await focusedNow(page)
  if (focused === null || seen.has(focused.key) || seen.size >= mostTabs) {
    return []
  }
  seen.add(focused.key)
  const rest = await withoutOutline(page, seen)
  return focused.outlined ? rest : [focused.name, ...rest]
}

const MOVED = 'movedWithLessMotion'
const movedSchema = z.array(z.string())

async function watchMotion(page: Page): Promise<void> {
  await page.evaluate((key) => {
    const moved: string[] = []
    const seen = new WeakSet<Animation>()
    const inspect = (event: Event) => {
      const { target } = event
      if (!(target instanceof Element)) {
        return
      }
      for (const animation of target.getAnimations()) {
        const { effect } = animation
        if (
          seen.has(animation) ||
          !(animation.timeline instanceof DocumentTimeline) ||
          !(effect instanceof KeyframeEffect) ||
          effect.target !== target ||
          effect.pseudoElement !== null
        ) {
          continue
        }
        seen.add(animation)
        const timing = effect.getComputedTiming()
        if (timing.iterations === Infinity) {
          continue
        }
        const now = animation.currentTime
        animation.currentTime = timing.delay ?? 0
        const start = target.getBoundingClientRect()
        animation.currentTime = Number(timing.endTime ?? 0)
        const end = target.getBoundingClientRect()
        animation.currentTime = now
        const changed = (
          [
            ['place', start.x - end.x],
            ['place', start.y - end.y],
            ['size', start.width - end.width],
            ['size', start.height - end.height],
          ] as const
        )
          .filter(([, by]) => Math.abs(by) > 1)
          .map(([what]) => what)
        if (changed.length > 0) {
          const slot = target.getAttribute('data-slot') ?? target.localName
          moved.push(
            `${slot} changes its ${[...new Set(changed)].join(' and ')} while it opens`,
          )
        }
      }
    }
    document.addEventListener('animationstart', inspect, true)
    document.addEventListener('transitionrun', inspect, true)
    Reflect.set(window, key, moved)
  }, MOVED)
}

async function movedWithLessMotion(page: Page): Promise<string[]> {
  const moved = await page.evaluate((key) => {
    const found: unknown = Reflect.get(window, key)
    return found
  }, MOVED)
  return movedSchema.parse(moved)
}

function visiblyOpen(page: Page): Promise<number> {
  return page.locator(opened).filter({ visible: true }).count()
}

async function scanOpened(
  page: Page,
  theme: string,
  index: number,
  lessMotion: boolean,
): Promise<void> {
  await openGuide(page, theme)
  const opener = page.locator(openers).nth(index)
  const name = (await opener.innerText()).trim() || `number ${index + 1}`
  const alreadyThere = await visiblyOpen(page)
  const ownMotion = await hasOwnMotion(page)
  if (lessMotion && ownMotion) {
    await watchMotion(page)
  }
  await expectNothingJumps(page, `"${name}" opened`, async () => {
    await opener.click()
    await expect
      .poll(
        () => visiblyOpen(page),
        `"${name}" in the design guide says it opens something, but nothing opened`,
      )
      .toBeGreaterThan(alreadyThere)
  })
  if (lessMotion && ownMotion) {
    expect(
      await movedWithLessMotion(page),
      `"${name}" moves or changes size when it opens, though less motion is asked for. Use duration-(--motion-panel) for what moves: it is 0 then. Keep only colour and fades, with duration-(--motion-menu).`,
    ).toEqual([])
  }
  await expectCleanDesign(page, `open-${index + 1}`, false)
}

for (const size of sizes) {
  for (const theme of themes) {
    test(`the design guide looks right on ${size.name} in ${theme}`, async ({
      page,
    }) => {
      await page.setViewportSize(size)
      await openGuide(page, theme)
      await expectCleanDesign(page)
    })
  }

  test(`default controls share height, corners and text size on ${size.name}`, async ({
    page,
  }) => {
    await page.setViewportSize(size)
    await openGuide(page, 'light')
    const controls = await page
      .locator(defaultControls)
      .evaluateAll((elements) =>
        elements.map((element) => {
          const style = getComputedStyle(element)
          return {
            slot: element.dataset.slot ?? '',
            text: element.textContent,
            shape: [style.height, style.borderRadius, style.fontSize].join(
              ' / ',
            ),
          }
        }),
      )
    const button = controls.find(({ slot }) => slot === 'button')
    expect(
      controls.map(({ slot }) => slot),
      'Show a default button and input in src/components/design-guide.tsx',
    ).toEqual(expect.arrayContaining(['button', 'input']))

    expect(
      controls.filter(({ shape }) => shape !== button?.shape),
      `A default button is ${button?.shape} (height / corners / text size). Tune the other components in src/components/ui to match.`,
    ).toEqual([])
  })
}

for (const { size, theme, motion } of menusOpenIn) {
  test(`what opens in the design guide looks right on ${size.name} in ${theme}`, async ({
    page,
  }) => {
    await page.setViewportSize(size)
    await page.emulateMedia({ reducedMotion: motion })
    await openGuide(page, theme)
    const count = await page.locator(openers).count()
    test.setTimeout(pageTimeoutMs + count * openTimeoutMs)
    await Array.from({ length: count }, (_, index) => index).reduce(
      (before, index) =>
        before.then(() => scanOpened(page, theme, index, motion === 'reduce')),
      Promise.resolve(),
    )
  })
}

test('the colours in use are easy to read and to see, in light and dark', async ({
  page,
}) => {
  await openGuide(page, 'light')
  const problems = (await hasOwnMotion(page)) ? await colourProblems(page) : []
  expect(
    problems,
    'Change these colours in src/index.css, in :root for light and .dark for dark. Text needs 4.5 to 1, and chart colours and the focus ring need 3 to 1.',
  ).toEqual([])
})

for (const colours of ['normal colours', 'high contrast']) {
  test(`every control shows an outline when the keyboard reaches it, in ${colours}`, async ({
    page,
  }) => {
    await page.emulateMedia({
      forcedColors: colours === 'high contrast' ? 'active' : 'none',
    })
    await openGuide(page, 'light')
    const missing = (await hasOwnMotion(page)) ? await withoutOutline(page) : []
    expect(
      missing,
      'These controls show no outline when they have the keyboard focus. Give them focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring in src/components/ui, and no outline-none. A soft ring made with a shadow is gone in high contrast mode.',
    ).toEqual([])
  })
}
