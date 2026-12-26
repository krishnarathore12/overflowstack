import { Hint } from '@/components/patterns/hint'
import { ApiError } from '@/lib/api/client'

export function RequestId({ error }: { error: unknown }) {
  if (!(error instanceof ApiError) || error.requestId === null) {
    return null
  }
  return (
    <Hint className="wrap-anywhere">
      Request ID: <code>{error.requestId}</code>
    </Hint>
  )
}
