import { Link } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'

type NotePagesProps = {
  page: number
  pages: number
}

export function NotePages({ page, pages }: NotePagesProps) {
  if (pages <= 1) {
    return null
  }
  return (
    <nav aria-label="Pages" className="flex items-center gap-4">
      {page > 1 && (
        <Button asChild variant="outline">
          <Link
            from="/notes"
            to="."
            search={(current) => ({ ...current, page: page - 1 })}
          >
            Previous
          </Link>
        </Button>
      )}
      <p className="text-muted-foreground">
        Page {page} of {pages}
      </p>
      {page < pages && (
        <Button asChild variant="outline">
          <Link
            from="/notes"
            to="."
            search={(current) => ({ ...current, page: page + 1 })}
          >
            Next
          </Link>
        </Button>
      )}
    </nav>
  )
}
