import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

import { expect } from '@playwright/test'
import { z } from 'zod'

import { test } from '../browser-test.ts'
import { expectCleanDesign } from '../design-scan.ts'

const pageCode = /\/assets\/design-[^/]+\.js$/

const appConfigSchema = z.object({ name: z.string().min(1) })

function expectedAppName(): string {
  const path = fileURLToPath(new URL('../../app.json', import.meta.url))
  if (!existsSync(path)) {
    return 'overflowstack app'
  }
  return appConfigSchema.parse(JSON.parse(readFileSync(path, 'utf8'))).name
}

test('the page title is the app name', async ({ page }) => {
  await page.goto('/')

  await expect(page).toHaveTitle(expectedAppName())
})

test('the start page leads to the first feature', async ({ page }) => {
  await page.goto('/')

  await expect(page).toHaveURL(/\/[a-z][\w-]*$/)
  await expect(page.getByRole('main').getByRole('heading')).not.toHaveCount(0)
  await expect(
    page.getByRole('heading', { name: 'Page not found' }),
  ).toHaveCount(0)
})

test('an unknown address looks right', async ({ page }) => {
  await page.goto('/nowhere')
  await expect(
    page.getByRole('heading', { name: 'Page not found' }),
  ).toBeVisible()
  await expectCleanDesign(page)
})

test('a page that is still loading looks right', async ({ page }) => {
  await page.route(pageCode, () => undefined)
  await page.goto('/design')
  await expect(page.getByText('Loading page…')).toBeAttached()
  await expectCleanDesign(page)
})

test('a page that fails to load looks right', async ({ page }) => {
  await page.route(pageCode, (route) => route.abort())
  await page.goto('/design')
  await expect(
    page.getByRole('heading', { name: 'This page did not load' }),
  ).toBeVisible()
  await expectCleanDesign(page)
})

test('a row or card that opens something opens from anywhere on it, but not from its buttons', async ({
  page,
}) => {
  await page.goto('/design')
  const row = page
    .getByRole('listitem')
    .filter({ has: page.getByRole('link', { name: 'Invoice 1041' }) })
  await row.getByRole('button', { name: 'Remove' }).click()
  await expect(page).toHaveURL(/\/design$/)

  const box = await row.boundingBox()
  expect(box).not.toBeNull()
  await page.mouse.click(
    (box?.x ?? 0) + (box?.width ?? 0) - 120,
    (box?.y ?? 0) + (box?.height ?? 0) / 2,
  )
  await expect(page).toHaveURL(/\/design#opened-row$/)

  const card = page
    .locator('[data-slot=card]')
    .filter({ has: page.getByRole('link', { name: 'Monthly plan' }) })
  await card.getByRole('button', { name: 'Change' }).click()
  await expect(page).toHaveURL(/\/design#opened-row$/)
  const corner = await card.boundingBox()
  await page.mouse.click(
    (corner?.x ?? 0) + (corner?.width ?? 0) - 8,
    (corner?.y ?? 0) + (corner?.height ?? 0) - 8,
  )
  await expect(page).toHaveURL(/\/design#opened-card$/)
})
