import { Link } from '@tanstack/react-router'

import { House } from '@/components/icons'
import { PageHeader } from '@/components/patterns/page-header'
import { Button } from '@/components/ui/button'

export function NotFoundScreen() {
  return (
    <div className="flex flex-col items-start gap-3">
      <PageHeader
        title="Page not found"
        description="There is nothing at this address."
      />
      <Button asChild variant="outline">
        <Link to="/">
          <House data-icon="inline-start" />
          Go to the start page
        </Link>
      </Button>
    </div>
  )
}
