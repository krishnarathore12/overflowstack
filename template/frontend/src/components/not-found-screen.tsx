import { Link } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'

export function NotFoundScreen() {
  return (
    <div className="flex flex-col items-start gap-3">
      <h1 className="text-3xl font-semibold tracking-tight">Page not found</h1>
      <p>There is nothing at this address.</p>
      <Button asChild variant="outline">
        <Link to="/">Go to the start page</Link>
      </Button>
    </div>
  )
}
