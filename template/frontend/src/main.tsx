import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { RouterProvider } from '@tanstack/react-router'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import './index.css'
import { ApiError } from './lib/api/client'
import { createAppRouter } from './router'

const rootElement = document.getElementById('root')
if (rootElement === null) {
  throw new Error('index.html has no #root element')
}

const RETRIES = 3

function worthRetrying(failures: number, error: Error): boolean {
  const refused = error instanceof ApiError && error.status < 500
  return !refused && failures < RETRIES
}

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: worthRetrying } },
})
const router = createAppRouter()

createRoot(rootElement).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
