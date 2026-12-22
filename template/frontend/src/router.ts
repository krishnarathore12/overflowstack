import { createRouter, type RouterHistory } from '@tanstack/react-router'

import { ErrorScreen } from '@/components/error-screen'
import { LoadingScreen } from '@/components/loading-screen'
import { NotFoundScreen } from '@/components/not-found-screen'

import { routeTree } from './routeTree.gen'

export function createAppRouter(history?: RouterHistory) {
  return createRouter({
    routeTree,
    defaultErrorComponent: ErrorScreen,
    defaultPendingComponent: LoadingScreen,
    defaultNotFoundComponent: NotFoundScreen,
    ...(history === undefined ? {} : { history }),
  })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof createAppRouter>
  }
}
