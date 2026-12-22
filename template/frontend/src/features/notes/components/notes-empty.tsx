import { Link } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'

import type { NotesSearch } from '../schema'

type NotesEmptyProps = {
  pages: number
  search: NotesSearch
}

export function NotesEmpty({ pages, search }: NotesEmptyProps) {
  if (pages > 0) {
    return (
      <div className="flex flex-col items-start gap-3 border-t py-6">
        <p className="font-medium">There is no page {search.page}.</p>
        <Button asChild variant="outline">
          <Link to="/notes" search={{ q: search.q }}>
            Go to the first page
          </Link>
        </Button>
      </div>
    )
  }
  if (search.q !== '') {
    return (
      <div className="flex flex-col items-start gap-3 border-t py-6">
        <p className="font-medium wrap-anywhere">
          No notes contain “{search.q}”.
        </p>
        <Button asChild variant="outline">
          <Link to="/notes">Show all notes</Link>
        </Button>
      </div>
    )
  }
  return (
    <div className="border-t py-6">
      <p className="font-medium">No notes yet.</p>
      <p className="text-muted-foreground">Add the first one above.</p>
    </div>
  )
}
