import { type ErrorComponentProps, useRouter } from '@tanstack/react-router'

import { RequestId } from '@/components/request-id'
import { Button } from '@/components/ui/button'

export function ErrorScreen({ error, reset }: ErrorComponentProps) {
  const router = useRouter()

  return (
    <div role="alert" className="flex flex-col items-start gap-3">
      <h1 className="text-3xl font-semibold tracking-tight">
        This page did not load
      </h1>
      <p>Something went wrong. Try again in a moment.</p>
      <RequestId error={error} />
      <Button
        variant="outline"
        onClick={() => {
          reset()
          void router.invalidate()
        }}
      >
        Try again
      </Button>
    </div>
  )
}
