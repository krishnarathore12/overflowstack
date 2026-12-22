import { ApiError } from '@/lib/api/client'

export function RequestId({ error }: { error: unknown }) {
  if (!(error instanceof ApiError) || error.requestId === null) {
    return null
  }
  return (
    <p className="text-sm wrap-anywhere text-muted-foreground">
      Request ID: <code>{error.requestId}</code>
    </p>
  )
}
