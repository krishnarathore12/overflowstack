import { vi } from 'vitest'

type RecordedRequest = {
  method: string
  path: string
  query: Record<string, string>
  body: unknown
}

type Route = (request: RecordedRequest) => Response | Promise<Response>

type FakeApi = {
  requests: RecordedRequest[]
  on: (method: string, path: string, route: Route) => void
}

export function installFakeApi(): FakeApi {
  const requests: RecordedRequest[] = []
  const routes = new Map<string, Route>()

  const handle = async (request: Request): Promise<Response> => {
    const url = new URL(request.url)
    const recorded: RecordedRequest = {
      method: request.method,
      path: url.pathname,
      query: Object.fromEntries(url.searchParams),
      body: request.body === null ? null : await request.json(),
    }
    requests.push(recorded)
    const route = routes.get(`${recorded.method} ${recorded.path}`)
    if (route === undefined) {
      return Response.json({ detail: 'Not Found' }, { status: 404 })
    }
    return route(recorded)
  }

  vi.stubGlobal('fetch', handle)

  return {
    requests,
    on: (method, path, route) => {
      routes.set(`${method} ${path}`, route)
    },
  }
}
