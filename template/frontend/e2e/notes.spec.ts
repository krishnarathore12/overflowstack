import { randomUUID } from 'node:crypto'

import { expect, type Page } from '@playwright/test'

import { test } from '../browser-test.ts'
import { expectCleanDesign } from '../design-scan.ts'

const notesApi = /\/api\/notes(\?|$)/

async function expectCleanAtBothWidths(page: Page): Promise<void> {
  await expectCleanDesign(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await expectCleanDesign(page)
}

test('a note added through the form is listed first and survives a reload', async ({
  page,
}) => {
  const title = `Buy milk ${randomUUID()}`

  await page.goto('/notes')
  await page.getByLabel('Title').fill(title)
  await page.getByRole('button', { name: 'Add note' }).click()

  const rows = page.getByRole('listitem')
  await expect(rows.first()).toContainText(title)
  await expect(page.getByLabel('Title')).toHaveValue('')
  await expect(rows.first()).toHaveAttribute('data-fresh')
  await expect(page.locator('li[data-fresh]')).toHaveCount(1)

  await page.reload()
  await expect(rows.first()).toContainText(title)
  await expect(page.locator('li[data-fresh]')).toHaveCount(0)
})

test('a removed note can be brought back until the list loads again', async ({
  page,
  request,
}) => {
  const marker = randomUUID()
  const older = `Older ${marker}`
  const title = `Call Sam ${marker}`
  const first = await request.post('/api/notes', { data: { title: older } })
  const second = await request.post('/api/notes', { data: { title } })
  expect([first.status(), second.status()]).toEqual([201, 201])

  await page.goto('/notes')
  const row = page.getByRole('listitem').filter({ hasText: title })
  const below = page.getByRole('listitem').filter({ hasText: older })
  const height = (await row.boundingBox())?.height
  const top = (await below.boundingBox())?.y
  await row.getByRole('button', { name: `Remove ${title}` }).click()

  const undo = row.getByRole('button', { name: 'Undo' })
  await expect(undo).toBeFocused()
  await expect(row).toContainText(`${title} removed`)
  expect((await row.boundingBox())?.height).toBe(height)
  expect((await below.boundingBox())?.y).toBe(top)
  await undo.click()

  const remove = row.getByRole('button', { name: `Remove ${title}` })
  await expect(remove).toBeFocused()
  await remove.click()
  await expect(undo).toBeFocused()

  await page.reload()
  await expect(page.getByRole('heading', { name: 'Notes' })).toBeVisible()
  await expect(page.getByText(title)).toHaveCount(0)
})

test('the list looks right', async ({ page }) => {
  const notes = ['Buy milk', 'a'.repeat(200)].map((title, index) => ({
    id: index + 1,
    title,
    created_at: '2026-01-01T09:00:00Z',
  }))
  await page.route(notesApi, (route) =>
    route.fulfill({ json: { items: notes, pages: 3 } }),
  )
  await page.goto('/notes')
  await expect(page.getByRole('listitem')).toHaveCount(notes.length)
  await expectCleanAtBothWidths(page)
})

test('a removed note with a long title looks right', async ({ page }) => {
  const title = 'a'.repeat(200)
  await page.route(notesApi, (route) =>
    route.fulfill({
      json: {
        items: [{ id: 1, title, created_at: '2026-01-01T09:00:00Z' }],
        pages: 1,
      },
    }),
  )
  await page.route('**/api/notes/1', (route) => route.fulfill({ status: 204 }))
  await page.goto('/notes')
  await page.getByRole('button', { name: `Remove ${title}` }).click()
  await expect(page.getByRole('button', { name: 'Undo' })).toBeFocused()
  await expectCleanAtBothWidths(page)
})

test('the empty list looks right', async ({ page }) => {
  await page.route(notesApi, (route) =>
    route.fulfill({ json: { items: [], pages: 0 } }),
  )
  await page.goto('/notes#empty')
  await expect(page.getByText('No notes yet.')).toBeVisible()
  await expectCleanAtBothWidths(page)
})

async function openAfterAFailure(page: Page): Promise<void> {
  await page.clock.install()
  await page.route(notesApi, (route) =>
    route.fulfill({
      status: 500,
      headers: { 'X-Request-ID': 'abc123' },
      json: {},
    }),
  )
  await page.goto('/notes#error')
  await expect(async () => {
    await page.clock.runFor(5_000)
    await expect(page.getByText('Could not load notes.')).toBeVisible({
      timeout: 100,
    })
  }).toPass()
  await page.clock.resume()
}

test('a failure to load looks right', async ({ page }) => {
  await openAfterAFailure(page)
  await expectCleanAtBothWidths(page)
})

test('a failure to load shows the ID of the request', async ({ page }) => {
  await openAfterAFailure(page)
  await expect(page.getByText('abc123')).toBeVisible()
})

test('a blank title is rejected in the form', async ({ page }) => {
  await page.goto('/notes')
  await page.getByLabel('Title').fill('   ')
  await page.getByRole('button', { name: 'Add note' }).click()

  await expect(page.getByText('Title is required')).toBeVisible()
})

test('a title longer than 200 characters is rejected in the form', async ({
  page,
}) => {
  await page.goto('/notes')
  await page.getByLabel('Title').fill('a'.repeat(201))
  await page.getByRole('button', { name: 'Add note' }).click()

  await expect(
    page.getByText('Title must be at most 200 characters'),
  ).toBeVisible()
})

test('notes can be opened from the header', async ({ page }) => {
  await page.goto('/nowhere')
  const link = page
    .getByRole('navigation', { name: 'Main' })
    .getByRole('link', { name: 'Notes' })
  await expect(link, 'Link to it in src/routes/__root.tsx').toBeVisible()
  await link.click()

  await expect(page.getByRole('heading', { name: 'Notes' })).toBeVisible()
})

test('the page and the filter survive a reload and the back button', async ({
  page,
  request,
}) => {
  const marker = randomUUID()
  const created = await Promise.all(
    Array.from({ length: 21 }, (_, index) =>
      request.post('/api/notes', { data: { title: `${marker} ${index}` } }),
    ),
  )
  expect(created.map((response) => response.status())).toEqual(
    Array.from({ length: 21 }, () => 201),
  )

  await page.goto('/notes')
  await page.getByLabel('Find notes').fill(marker)
  await page.getByRole('button', { name: 'Find' }).click()
  await expect(page.getByText('Page 1 of 2')).toBeVisible()
  await expect(page.getByRole('listitem')).toHaveCount(20)

  await page.getByRole('link', { name: 'Next' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(1)

  await page.reload()
  await expect(page.getByText('Page 2 of 2')).toBeVisible()
  await expect(page.getByLabel('Find notes')).toHaveValue(marker)

  await page.goBack()
  await expect(page.getByText('Page 1 of 2')).toBeVisible()
})

test('a filter that matches nothing looks right', async ({ page }) => {
  await page.route(notesApi, (route) =>
    route.fulfill({ json: { items: [], pages: 0 } }),
  )
  await page.goto(`/notes?q=${'a'.repeat(200)}#empty`)
  await expect(page.getByText('No notes contain')).toBeVisible()
  await expectCleanAtBothWidths(page)
})
