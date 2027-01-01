import { getRouteApi } from '@tanstack/react-router'

import { CircleAlert, RotateCw } from '@/components/icons'
import { Row, RowList, RowListLoading } from '@/components/patterns/row-list'
import { RequestId } from '@/components/request-id'
import { Button } from '@/components/ui/button'
import {
  Empty,
  EmptyContent,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty'

import { useNotes } from '../hooks'
import { NotePages } from './note-pages'
import { NotesEmpty } from './notes-empty'

const route = getRouteApi('/notes')

export function NoteList() {
  const search = route.useSearch()
  const notes = useNotes(search)

  if (notes.isPending) {
    return <RowListLoading rows={5} label="Loading notes…" />
  }
  if (notes.isError) {
    return (
      <Empty>
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <CircleAlert />
          </EmptyMedia>
          <EmptyTitle role="alert">Could not load notes.</EmptyTitle>
          <RequestId error={notes.error} />
        </EmptyHeader>
        <EmptyContent>
          <Button
            variant="outline"
            busy={notes.isFetching}
            busyLabel="Loading notes"
            onClick={() => {
              void notes.refetch()
            }}
          >
            <RotateCw data-icon="inline-start" />
            Try again
          </Button>
        </EmptyContent>
      </Empty>
    )
  }
  if (notes.data.items.length === 0) {
    return <NotesEmpty pages={notes.data.pages} search={search} />
  }
  return (
    <div className="flex flex-col gap-4" aria-busy={notes.isPlaceholderData}>
      <RowList>
        {notes.data.items.map((note) => (
          <Row key={note.id}>{note.title}</Row>
        ))}
      </RowList>
      <NotePages page={search.page} pages={notes.data.pages} />
    </div>
  )
}
