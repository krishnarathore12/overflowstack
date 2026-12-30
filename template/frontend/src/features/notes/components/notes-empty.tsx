import { Link } from '@tanstack/react-router'

import { Inbox, SearchX } from '@/components/icons'
import { Button } from '@/components/ui/button'
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty'

import type { NotesSearch } from '../schema'

type NotesEmptyProps = {
  pages: number
  search: NotesSearch
}

export function NotesEmpty({ pages, search }: NotesEmptyProps) {
  if (pages > 0) {
    return (
      <Empty>
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <SearchX />
          </EmptyMedia>
          <EmptyTitle>There is no page {search.page}.</EmptyTitle>
        </EmptyHeader>
        <EmptyContent>
          <Button asChild variant="outline">
            <Link to="/notes" search={{ q: search.q }}>
              Go to the first page
            </Link>
          </Button>
        </EmptyContent>
      </Empty>
    )
  }
  if (search.q !== '') {
    return (
      <Empty>
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <SearchX />
          </EmptyMedia>
          <EmptyTitle className="wrap-anywhere">
            No notes contain “{search.q}”.
          </EmptyTitle>
        </EmptyHeader>
        <EmptyContent>
          <Button asChild variant="outline">
            <Link to="/notes">Show all notes</Link>
          </Button>
        </EmptyContent>
      </Empty>
    )
  }
  return (
    <Empty>
      <EmptyHeader>
        <EmptyMedia variant="icon">
          <Inbox />
        </EmptyMedia>
        <EmptyTitle>No notes yet.</EmptyTitle>
        <EmptyDescription>Add the first one above.</EmptyDescription>
      </EmptyHeader>
    </Empty>
  )
}
