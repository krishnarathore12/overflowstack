import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

globalThis.scrollTo = () => undefined

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
