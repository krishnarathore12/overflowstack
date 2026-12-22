import createClient from 'openapi-fetch'

import type { paths } from './schema'

export class ApiError extends Error {
  readonly status: number
  readonly requestId: string | null

  constructor(response: Response) {
    super(`The server answered ${response.status}`)
    this.name = 'ApiError'
    this.status = response.status
    this.requestId = response.headers.get('x-request-id')
  }
}

export const api = createClient<paths>({
  baseUrl: globalThis.location.origin,
  fetch: (request) => globalThis.fetch(request),
})

api.use({
  onResponse: ({ response }) => {
    if (!response.ok) {
      throw new ApiError(response)
    }
  },
})
