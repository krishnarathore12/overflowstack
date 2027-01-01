import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'

import { installFakeApi } from '@/test/fake-api'
import { renderPage } from '@/test/render'

const OLDER = { id: 1, title: 'Older note', created_at: '2026-01-01T09:00:00Z' }
const NEWER = { id: 2, title: 'Newer note', created_at: '2026-01-02T09:00:00Z' }

function onePage(...items: (typeof OLDER)[]) {
  return { items, pages: items.length === 0 ? 0 : 1 }
}

function listedTitles(): (string | undefined)[] {
  return screen
    .getAllByRole('listitem')
    .map((item) => item.textContent?.replace(/Remove$/, ''))
}

function rowOf(title: string): HTMLElement {
  const row = screen.getByText(title).closest('li')
  if (row === null) {
    throw new Error(`No row shows ${title}`)
  }
  return row
}

test('shows notes in the order the server returns them, newest first', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage(NEWER, OLDER)))

  renderPage('/notes')

  await screen.findByText('Newer note')
  expect(listedTitles()).toEqual(['Newer note', 'Older note'])
})

test('says so when there are no notes', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage()))

  renderPage('/notes')

  expect(await screen.findByText('No notes yet.')).toBeVisible()
})

test('reports a failure to load notes', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () =>
    Response.json({ detail: 'boom' }, { status: 500 }),
  )

  renderPage('/notes')

  expect(await screen.findByText('Could not load notes.')).toBeVisible()
})

test('shows the request ID of a failure to load notes', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () =>
    Response.json(
      { detail: 'boom' },
      { status: 500, headers: { 'X-Request-ID': 'abc123' } },
    ),
  )

  renderPage('/notes')

  expect(await screen.findByText('abc123')).toBeVisible()
})

test('tries again after a failure to load notes', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () =>
    Response.json({ detail: 'boom' }, { status: 500 }),
  )

  renderPage('/notes')
  const tryAgain = await screen.findByRole('button', { name: 'Try again' })
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage(OLDER)))
  await user.click(tryAgain)

  expect(await screen.findByText('Older note')).toBeVisible()
})

test('says that notes are loading', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage()))

  renderPage('/notes')

  expect(await screen.findByText('Loading notes…')).toBeInTheDocument()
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
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage(...stored)))
  fakeApi.on('POST', '/api/notes', () => {
    stored.unshift(created)
    return Response.json(created, { status: 201 })
  })

  renderPage('/notes')
  await screen.findByText('Newer note')
  await user.type(screen.getByLabelText('Title'), '  Buy milk  ')
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  await screen.findByText('Buy milk')
  expect(listedTitles()).toEqual(['Buy milk', 'Newer note', 'Older note'])
  expect(
    fakeApi.requests.filter((request) => request.method === 'POST'),
  ).toEqual([
    {
      method: 'POST',
      path: '/api/notes',
      query: {},
      body: { title: 'Buy milk' },
    },
  ])
  expect(screen.getByLabelText('Title')).toHaveValue('')
})

test('shows a note added before the list has loaded', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  const waiting: ((response: Response) => void)[] = []
  const slowList = () =>
    new Promise<Response>((resolve) => {
      waiting.push(resolve)
    })
  fakeApi.on('GET', '/api/notes', slowList)
  fakeApi.on('POST', '/api/notes', () => {
    fakeApi.on('GET', '/api/notes', () => Response.json(onePage(NEWER)))
    return Response.json(NEWER, { status: 201 })
  })

  renderPage('/notes')
  await user.type(await screen.findByLabelText('Title'), 'Newer note')
  await user.click(screen.getByRole('button', { name: 'Add note' }))
  await waitFor(() => {
    expect(fakeApi.requests.map(({ method }) => method)).toContain('POST')
  })
  waiting[0]?.(Response.json(onePage()))

  expect(await screen.findByText('Newer note')).toBeVisible()
})

test('rejects a blank title without calling the server', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage()))

  renderPage('/notes')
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
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage()))
  fakeApi.on('POST', '/api/notes', () =>
    Response.json(
      { id: 1, title, created_at: '2026-01-03T09:00:00Z' },
      { status: 201 },
    ),
  )

  renderPage('/notes')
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
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage()))

  renderPage('/notes')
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
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage()))
  fakeApi.on('POST', '/api/notes', () =>
    Response.json({ detail: 'boom' }, { status: 500 }),
  )

  renderPage('/notes')
  await screen.findByText('No notes yet.')
  await user.type(screen.getByLabelText('Title'), 'Buy milk')
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  const alert = await screen.findByRole('alert')
  await within(alert).findByText('Could not save the note.')
  expect(screen.getByLabelText('Title')).toHaveValue('Buy milk')
})

test('asks for the page and the filter in the address', async () => {
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () =>
    Response.json({ items: [OLDER], pages: 3 }),
  )

  renderPage('/notes?page=2&q=123')

  expect(await screen.findByText('Page 2 of 3')).toBeVisible()
  expect(screen.getByLabelText('Find notes')).toHaveValue('123')
  expect(fakeApi.requests.map((request) => request.query)).toEqual([
    { page: '2', q: '123' },
  ])
})

test.each(['page=0', 'page=two', 'page=1.5', 'page=10001', ''])(
  'opens the first page when the address says "%s"',
  async (query) => {
    const fakeApi = installFakeApi()
    fakeApi.on('GET', '/api/notes', () => Response.json(onePage(OLDER)))

    renderPage(`/notes?${query}`)

    await screen.findByText('Older note')
    expect(fakeApi.requests[0]?.query).toEqual({ page: '1', q: '' })
  },
)

test('filtering starts again at the first page and keeps the filter in the address', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', ({ query }) =>
    Response.json(
      query.q === 'old' ? onePage(OLDER) : { items: [NEWER], pages: 3 },
    ),
  )

  const router = renderPage('/notes?page=3')
  await screen.findByText('Newer note')
  await user.type(screen.getByLabelText('Find notes'), 'old')
  await user.click(screen.getByRole('button', { name: 'Find' }))

  expect(await screen.findByText('Older note')).toBeVisible()
  expect(router.state.location.search).toEqual({ q: 'old' })
})

test('moves between pages and keeps the filter', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', ({ query }) =>
    Response.json({ items: query.page === '1' ? [NEWER] : [OLDER], pages: 2 }),
  )

  const router = renderPage('/notes?q=note')
  await user.click(await screen.findByRole('link', { name: 'Next' }))

  expect(await screen.findByText('Older note')).toBeVisible()
  expect(router.state.location.search).toEqual({ q: 'note', page: 2 })
  expect(screen.queryByRole('link', { name: 'Next' })).not.toBeInTheDocument()

  await user.click(screen.getByRole('link', { name: 'Previous' }))
  expect(await screen.findByText('Newer note')).toBeVisible()
  expect(router.state.location.search).toEqual({ q: 'note' })
})

test('says so when no note matches the filter', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', ({ query }) =>
    Response.json(query.q === '' ? onePage(OLDER) : onePage()),
  )

  renderPage('/notes?q=zebra')

  expect(await screen.findByText('No notes contain “zebra”.')).toBeVisible()
  await user.click(screen.getByRole('link', { name: 'Show all notes' }))
  expect(await screen.findByText('Older note')).toBeVisible()
  expect(screen.getByLabelText('Find notes')).toHaveValue('')
})

test('offers the first page when the address is past the last one', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', ({ query }) =>
    Response.json({ items: query.page === '1' ? [OLDER] : [], pages: 1 }),
  )

  renderPage('/notes?page=9')

  expect(await screen.findByText('There is no page 9.')).toBeVisible()
  await user.click(screen.getByRole('link', { name: 'Go to the first page' }))
  expect(await screen.findByText('Older note')).toBeVisible()
})

test('a new note is shown even when another page was open', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', ({ query }) =>
    Response.json({ items: query.page === '1' ? [NEWER] : [OLDER], pages: 2 }),
  )
  fakeApi.on('POST', '/api/notes', () => Response.json(NEWER, { status: 201 }))

  const router = renderPage('/notes?page=2')
  await screen.findByText('Older note')
  await user.type(screen.getByLabelText('Title'), 'Newer note')
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  expect(await screen.findByText('Newer note')).toBeVisible()
  expect(router.state.location.search).toEqual({})
})

test('marks only the note that was just added as new', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  const created = {
    id: 3,
    title: 'Buy milk',
    created_at: '2026-01-03T09:00:00Z',
  }
  const stored = [NEWER]
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage(...stored)))
  fakeApi.on('POST', '/api/notes', () => {
    stored.unshift(created)
    return Response.json(created, { status: 201 })
  })

  renderPage('/notes')
  await screen.findByText('Newer note')
  expect(rowOf('Newer note')).not.toHaveAttribute('data-fresh')
  await user.type(screen.getByLabelText('Title'), 'Buy milk')
  await user.click(screen.getByRole('button', { name: 'Add note' }))

  await screen.findByText('Buy milk')
  expect(rowOf('Buy milk')).toHaveAttribute('data-fresh')
  expect(rowOf('Newer note')).not.toHaveAttribute('data-fresh')
})

test('a removed note leaves its row with Undo, which brings it back', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage(NEWER, OLDER)))
  fakeApi.on(
    'DELETE',
    '/api/notes/2',
    () => new Response(null, { status: 204 }),
  )
  fakeApi.on('POST', '/api/notes/2/restore', () => Response.json(NEWER))

  renderPage('/notes')
  await screen.findByText('Newer note')
  await user.click(screen.getByRole('button', { name: 'Remove Newer note' }))

  const undo = await screen.findByRole('button', { name: 'Undo' })
  expect(undo).toHaveFocus()
  expect(undo).toHaveAccessibleDescription('Newer note removed')
  expect(screen.getAllByRole('listitem')).toHaveLength(2)
  await user.click(undo)

  const remove = await screen.findByRole('button', {
    name: 'Remove Newer note',
  })
  expect(remove).toHaveFocus()
  expect(
    fakeApi.requests.map(({ method, path }) => `${method} ${path}`),
  ).toEqual([
    'GET /api/notes',
    'DELETE /api/notes/2',
    'POST /api/notes/2/restore',
  ])
})

test('a removed note does not look kept after a visit to another page', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  let visits = 0
  fakeApi.on('GET', '/api/notes', ({ query }) => {
    if (query.page === '2') {
      return Response.json({ items: [OLDER], pages: 2 })
    }
    visits += 1
    return visits === 1
      ? Response.json({ items: [NEWER], pages: 2 })
      : new Promise<Response>(() => undefined)
  })
  fakeApi.on(
    'DELETE',
    '/api/notes/2',
    () => new Response(null, { status: 204 }),
  )

  renderPage('/notes')
  await user.click(
    await screen.findByRole('button', { name: 'Remove Newer note' }),
  )
  await screen.findByRole('button', { name: 'Undo' })
  await user.click(screen.getByRole('link', { name: 'Next' }))
  await screen.findByText('Older note')
  await user.click(screen.getByRole('link', { name: 'Previous' }))

  expect(await screen.findByRole('button', { name: 'Undo' })).toBeVisible()
})

test('a note that could not be removed stays, with the reason', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage(NEWER)))
  fakeApi.on('DELETE', '/api/notes/2', () =>
    Response.json(
      { detail: 'boom' },
      { status: 500, headers: { 'X-Request-ID': 'abc123' } },
    ),
  )

  renderPage('/notes')
  await user.click(
    await screen.findByRole('button', { name: 'Remove Newer note' }),
  )

  const row = rowOf('Newer note')
  expect(
    await within(row).findByText('Could not remove the note.'),
  ).toBeVisible()
  expect(within(row).getByText('abc123')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Undo' })).not.toBeInTheDocument()
})

test('says so when a removed note could not be brought back', async () => {
  const user = userEvent.setup()
  const fakeApi = installFakeApi()
  fakeApi.on('GET', '/api/notes', () => Response.json(onePage(NEWER)))
  fakeApi.on(
    'DELETE',
    '/api/notes/2',
    () => new Response(null, { status: 204 }),
  )
  fakeApi.on('POST', '/api/notes/2/restore', () =>
    Response.json({ detail: 'boom' }, { status: 500 }),
  )

  renderPage('/notes')
  await user.click(
    await screen.findByRole('button', { name: 'Remove Newer note' }),
  )
  await user.click(await screen.findByRole('button', { name: 'Undo' }))

  expect(
    await screen.findByText('Could not bring the note back.'),
  ).toBeVisible()
  expect(screen.getByRole('button', { name: 'Undo' })).toBeVisible()
})
