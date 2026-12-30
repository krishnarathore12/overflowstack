import { expect, type Page } from '@playwright/test'

import { test } from './browser-test.ts'
import { expectCleanDesign } from './design-scan.ts'

const desktop = { name: 'a desktop', width: 1280, height: 800 }
const phone = { name: 'a phone', width: 390, height: 844 }
const sizes = [desktop, phone]
const themes = ['light', 'dark']
const menusOpenIn = [
  { size: desktop, theme: 'light' },
  { size: phone, theme: 'dark' },
]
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
}

function visiblyOpen(page: Page): Promise<number> {
  return page.locator(opened).filter({ visible: true }).count()
}

async function scanOpened(
  page: Page,
  theme: string,
  index: number,
): Promise<void> {
  await openGuide(page, theme)
  const opener = page.locator(openers).nth(index)
  const name = (await opener.innerText()).trim() || `number ${index + 1}`
  const alreadyThere = await visiblyOpen(page)
  await opener.click()
  await expect
    .poll(
      () => visiblyOpen(page),
      `"${name}" in the design guide says it opens something, but nothing opened`,
    )
    .toBeGreaterThan(alreadyThere)
  await page.evaluate(() =>
    Promise.all(
      document
        .getAnimations()
        .filter(({ effect }) => effect?.getTiming().iterations !== Infinity)
        .map((animation) => animation.finished.catch(() => animation)),
    ),
  )
  await expectCleanDesign(page, `open-${index + 1}`)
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

for (const { size, theme } of menusOpenIn) {
  test(`what opens in the design guide looks right on ${size.name} in ${theme}`, async ({
    page,
  }) => {
    await page.setViewportSize(size)
    await openGuide(page, theme)
    const count = await page.locator(openers).count()
    test.setTimeout(pageTimeoutMs + count * openTimeoutMs)
    await Array.from({ length: count }, (_, index) => index).reduce(
      (before, index) => before.then(() => scanOpened(page, theme, index)),
      Promise.resolve(),
    )
  })
}
