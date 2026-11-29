import { randomUUID } from 'node:crypto'
import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

import { expect, test } from '@playwright/test'
import { z } from 'zod'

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
