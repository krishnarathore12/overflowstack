import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'

import { installFakeApi } from '@/test/fake-api'
import { renderWithQueryClient } from '@/test/render'

import { NotesPage } from './index'

const OLDER = { id: 1, title: 'Older note', created_at: '2026-01-01T09:00:00Z' }
const NEWER = { id: 2, title: 'Newer note', created_at: '2026-01-02T09:00:00Z' }

function listedTitles(): (string | null)[] {
  return screen.getAllByRole('listitem').map((item) => item.textContent)
}

test('shows notes in the order the server returns them, newest first', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json([NEWER, OLDER]))

  renderWithQueryClient(<NotesPage />)

  await screen.findByText('Newer note')
  expect(listedTitles()).toEqual(['Newer note', 'Older note'])
})

test('says so when there are no notes', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json([]))

  renderWithQueryClient(<NotesPage />)

  expect(await screen.findByText('No notes yet.')).toBeVisible()
})

test('reports a failure to load notes', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () =>
    Response.json({ detail: 'boom' }, { status: 500 }),
  )

  renderWithQueryClient(<NotesPage />)

  expect(await screen.findByText('Could not load notes.')).toBeVisible()
})

test('tries again after a failure to load notes', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () =>
    Response.json({ detail: 'boom' }, { status: 500 }),
  )

  renderWithQueryClient(<NotesPage />)
  const tryAgain = await screen.findByRole('button', { name: 'Try again' })
  fakeApi.on('GET', '/api/notes', () => Response.json([OLDER]))
  await user.click(tryAgain)

  expect(await screen.findByText('Older note')).toBeVisible()
})

test('says that notes are loading', () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json([]))

  renderWithQueryClient(<NotesPage />)

  expect(screen.getByRole('status')).toHaveTextContent('Loading notes…')
})

test('posts the trimmed title, shows the new note first and clears the form', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  const created = {
    id: 3,
    title: 'Buy milk',
    created_at: '2026-01-03T09:00:00Z',
  }
  const stored = [NEWER, OLDER]
  fakeApi.on('GET', '/api/notes', () => Response.json(stored))
  fakeApi.on('POST', '/api/notes', () => {
    stored.unshift(created)
    return Response.json(created, { status: 201 })
  })

  renderWithQueryClient(<NotesPage />)
  await screen.findByText('Newer note')
  await user.type(screen.getByLabelText('Title'), '  Buy milk  ')
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  await screen.findByText('Buy milk')
  expect(listedTitles()).toEqual(['Buy milk', 'Newer note', 'Older note'])
  expect(
    fakeApi.requests.filter((request) => request.method === 'POST'),
  ).toEqual([
    { method: 'POST', path: '/api/notes', body: { title: 'Buy milk' } },
  ])
  expect(screen.getByLabelText('Title')).toHaveValue('')
})

test('rejects a blank title without calling the server', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json([]))

  renderWithQueryClient(<NotesPage />)
  await screen.findByText('No notes yet.')
  await user.type(screen.getByLabelText('Title'), '   ')
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  expect(await screen.findByText('Title is required')).toBeVisible()
  expect(screen.getByLabelText('Title')).toBeInvalid()
  expect(fakeApi.requests.map((request) => request.method)).toEqual(['GET'])
})

test('accepts a title of exactly 200 characters', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  const title = 'a'.repeat(200)
  fakeApi.on('GET', '/api/notes', () => Response.json([]))
  fakeApi.on('POST', '/api/notes', () =>
    Response.json(
      { id: 1, title, created_at: '2026-01-03T09:00:00Z' },
      { status: 201 },
    ),
  )

  renderWithQueryClient(<NotesPage />)
  await screen.findByText('No notes yet.')
  await user.click(screen.getByLabelText('Title'))
  await user.paste(title)
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  await expect
    .poll(() => fakeApi.requests.map((request) => request.method))
    .toEqual(['GET', 'POST', 'GET'])
  expect(fakeApi.requests[1]?.body).toEqual({ title })
})

test('rejects a title of 201 characters without calling the server', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json([]))

  renderWithQueryClient(<NotesPage />)
  await screen.findByText('No notes yet.')
  await user.click(screen.getByLabelText('Title'))
  await user.paste('a'.repeat(201))
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  expect(
    await screen.findByText('Title must be at most 200 characters'),
  ).toBeVisible()
  expect(fakeApi.requests.map((request) => request.method)).toEqual(['GET'])
})

test('reports a failure to save and keeps what was typed', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json([]))
  fakeApi.on('POST', '/api/notes', () =>
    Response.json({ detail: 'boom' }, { status: 500 }),
  )

  renderWithQueryClient(<NotesPage />)
  await screen.findByText('No notes yet.')
  await user.type(screen.getByLabelText('Title'), 'Buy milk')
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  const alert = await screen.findByRole('alert')
  await within(alert).findByText('Could not save the note.')
  expect(screen.getByLabelText('Title')).toHaveValue('Buy milk')
})
