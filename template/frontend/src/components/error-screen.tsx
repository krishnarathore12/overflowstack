import { type ErrorComponentProps, useRouter } from '@tanstack/react-router'

import { RotateCw } from '@/components/icons'
import { PageHeader } from '@/components/patterns/page-header'
import { RequestId } from '@/components/request-id'
import { Button } from '@/components/ui/button'

export function ErrorScreen({ error, reset }: ErrorComponentProps) {
  const router = useRouter()

  return (
    <div role="alert" className="flex flex-col items-start gap-3">
      <PageHeader
        title="This page did not load"
        description="Something went wrong. Try again in a moment."
      />
      <RequestId error={error} />
      <Button
        variant="outline"
        onClick={() => {
          reset()
          void router.invalidate()
        }}
      >
        <RotateCw data-icon="inline-start" />
        Try again
      </Button>
    </div>
  )
}
