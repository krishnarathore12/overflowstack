import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from '@tanstack/react-router'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test, vi } from 'vitest'

import { ErrorScreen } from '@/components/error-screen'
import { ApiError } from '@/lib/api/client'
import { installFakeApi } from '@/test/fake-api'
import { renderPage } from '@/test/render'

test('an unknown address says so and leads back to the start page', async () => {
  const user = userEvent.setup()
  installFakeApi().on('GET', '/api/notes', () =>
    Response.json({ items: [], pages: 0 }),
  )

  const router = renderPage('/nowhere')

  expect(
    await screen.findByRole('heading', { name: 'Page not found' }),
  ).toBeVisible()
  await user.click(screen.getByRole('link', { name: 'Go to the start page' }))
  expect(await screen.findByRole('heading', { name: 'Notes' })).toBeVisible()
  expect(router.state.location.pathname).toBe('/notes')
})

test('a page that crashes shows the request ID and can be tried again', async () => {
  vi.spyOn(console, 'error').mockReturnValue()
  const user = userEvent.setup()
  const load = vi.fn<() => string>().mockImplementation(() => {
    throw new ApiError(
      new Response(null, {
        status: 500,
        headers: { 'X-Request-ID': 'abc123' },
      }),
    )
  })
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <p>{load()}</p> }),
    defaultErrorComponent: ErrorScreen,
    history: createMemoryHistory(),
  })

  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider<typeof router> router={router} />
    </QueryClientProvider>,
  )

  expect(await screen.findByText('abc123')).toBeVisible()
  load.mockReturnValue('Recovered')
  await user.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByText('Recovered')).toBeVisible()
})
