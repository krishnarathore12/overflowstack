import { getRouteApi } from '@tanstack/react-router'

import { CircleAlert, RotateCw } from '@/components/icons'
import { RemovedRow, Row, RowList } from '@/components/patterns/row-list'
import { RequestId } from '@/components/request-id'
import { Button } from '@/components/ui/button'
import {
  Empty,
  EmptyContent,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty'
import { FieldError } from '@/components/ui/field'
import { Skeleton } from '@/components/ui/skeleton'

import {
  useChangeNote,
  useJustAddedNote,
  useNotes,
  useRemovedNotes,
} from '../hooks'
import type { Note } from '../schema'
import { NotePages } from './note-pages'
import { NotesEmpty } from './notes-empty'

const route = getRouteApi('/notes')

type NoteRowProps = {
  note: Note
  fresh: boolean
  removed: boolean
}

function NoteRow({ note, fresh, removed }: NoteRowProps) {
  const change = useChangeNote()

  return (
    <Row
      fresh={fresh}
      actions={
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Remove ${note.title}`}
          onClick={() => {
            change.mutate({ id: note.id, removed: true })
          }}
        >
          Remove
        </Button>
      }
      removed={
        removed && (
          <RemovedRow
            name={note.title}
            problem={
              change.isError ? 'Could not bring the note back.' : undefined
            }
            onUndo={() => {
              change.mutate({ id: note.id, removed: false })
            }}
          />
        )
      }
    >
      {note.title}
      {change.isError && !removed && (
        <div className="flex flex-col gap-1 pt-1">
          <FieldError>Could not remove the note.</FieldError>
          <RequestId error={change.error} />
        </div>
      )}
    </Row>
  )
}

export function NoteList() {
  const search = route.useSearch()
  const notes = useNotes(search)
  const justAdded = useJustAddedNote()
  const removed = useRemovedNotes()

  if (notes.isPending) {
    return (
      <div className="flex flex-col gap-6 py-4">
        <output className="sr-only">Loading notes…</output>
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-4 w-3/5" />
      </div>
    )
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
            disabled={notes.isFetching}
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
          <NoteRow
            key={note.id}
            note={note}
            fresh={note.id === justAdded}
            removed={removed.has(note.id)}
          />
        ))}
      </RowList>
      <NotePages page={search.page} pages={notes.data.pages} />
    </div>
  )
}
