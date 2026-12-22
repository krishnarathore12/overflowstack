import { getRouteApi } from '@tanstack/react-router'

import { RequestId } from '@/components/request-id'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

import { useNotes } from '../hooks'
import { NotePages } from './note-pages'
import { NotesEmpty } from './notes-empty'

const route = getRouteApi('/notes')

export function NoteList() {
  const search = route.useSearch()
  const notes = useNotes(search)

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
      <div className="flex flex-col items-start gap-3 border-t py-6">
        <p role="alert">Could not load notes.</p>
        <RequestId error={notes.error} />
        <Button
          variant="outline"
          disabled={notes.isFetching}
          onClick={() => {
            void notes.refetch()
          }}
        >
          Try again
        </Button>
      </div>
    )
  }
  if (notes.data.items.length === 0) {
    return <NotesEmpty pages={notes.data.pages} search={search} />
  }
  return (
    <div className="flex flex-col gap-4" aria-busy={notes.isPlaceholderData}>
      <ul className="divide-y border-y">
        {notes.data.items.map((note) => (
          <li key={note.id} className="py-3 wrap-anywhere">
            {note.title}
          </li>
        ))}
      </ul>
      <NotePages page={search.page} pages={notes.data.pages} />
    </div>
  )
}
