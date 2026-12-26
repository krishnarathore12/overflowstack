import { expect, type Page } from '@playwright/test'

import { test } from '../browser-test.ts'
import { expectCleanDesign } from '../design-scan.ts'

const sizes = [
  { name: 'a desktop', width: 1280, height: 800 },
  { name: 'a phone', width: 390, height: 844 },
]
const themes = ['light', 'dark']
const defaultControls = [
  '[data-slot="button"][data-size="default"]',
  '[data-slot="input"]',
  '[data-slot="select-trigger"]:not([data-size="sm"])',
].join(', ')

async function openGuide(page: Page, theme: string): Promise<void> {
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
