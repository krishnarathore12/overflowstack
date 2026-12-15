import { randomUUID } from 'node:crypto'
import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

import { expect, test } from '@playwright/test'
import { z } from 'zod'

import { expectCleanDesign } from '../design-scan.ts'

const appConfigSchema = z.object({ name: z.string().min(1) })

function expectedAppName(): string {
  const path = fileURLToPath(new URL('../../app.json', import.meta.url))
  if (!existsSync(path)) {
    return 'overflowstack app'
  }
  return appConfigSchema.parse(JSON.parse(readFileSync(path, 'utf8'))).name
}

test('a note added through the form is listed first and survives a reload', async ({
  page,
}) => {
  const title = `Buy milk ${randomUUID()}`

  await page.goto('/')
  await page.getByLabel('Title').fill(title)
  await page.getByRole('button', { name: 'Add note' }).click()

  await expect(page.getByRole('listitem').first()).toHaveText(title)
  await expect(page.getByLabel('Title')).toHaveValue('')

  await page.reload()
  await expect(page.getByRole('listitem').first()).toHaveText(title)
})

test('the list looks right on a desktop and on a phone', async ({ page }) => {
  const notes = ['Buy milk', 'a'.repeat(200)].map((title, index) => ({
    id: index + 1,
    title,
    created_at: '2026-01-01T09:00:00Z',
  }))
  await page.route('**/api/notes', (route) => route.fulfill({ json: notes }))
  await page.goto('/')
  await expect(page.getByRole('listitem')).toHaveCount(notes.length)
  await expectCleanDesign(page)

  await page.setViewportSize({ width: 390, height: 844 })
  await expectCleanDesign(page)
})

test('the empty list looks right', async ({ page }) => {
  await page.route('**/api/notes', (route) => route.fulfill({ json: [] }))
  await page.goto('/')
  await expect(page.getByText('No notes yet.')).toBeVisible()
  await expectCleanDesign(page)
})

test('a failure to load looks right', async ({ page }) => {
  await page.clock.install()
  await page.route('**/api/notes', (route) =>
    route.fulfill({ status: 500, json: {} }),
  )
  await page.goto('/')
  await expect(async () => {
    await page.clock.runFor(5_000)
    await expect(page.getByText('Could not load notes.')).toBeVisible({
      timeout: 100,
    })
  }).toPass()
  await page.clock.resume()
  await expectCleanDesign(page)
})

test('a blank title is rejected in the form', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Title').fill('   ')
  await page.getByRole('button', { name: 'Add note' }).click()

  await expect(page.getByText('Title is required')).toBeVisible()
})

test('a title longer than 200 characters is rejected in the form', async ({
  page,
}) => {
  await page.goto('/')
  await page.getByLabel('Title').fill('a'.repeat(201))
  await page.getByRole('button', { name: 'Add note' }).click()

  await expect(
    page.getByText('Title must be at most 200 characters'),
  ).toBeVisible()
})

test('the page title is the app name', async ({ page }) => {
  await page.goto('/')

  await expect(page).toHaveTitle(expectedAppName())
})
