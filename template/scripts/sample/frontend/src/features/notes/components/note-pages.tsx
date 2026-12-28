import { Link } from '@tanstack/react-router'

import { Hint } from '@/components/patterns/hint'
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
      <Hint>
        Page {page} of {pages}
      </Hint>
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
