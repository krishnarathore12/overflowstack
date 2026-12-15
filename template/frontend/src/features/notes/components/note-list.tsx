import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

import { useNotes } from '../hooks'

export function NoteList() {
  const notes = useNotes()

  if (notes.isPending) {
    return (
      <div role="status" className="flex flex-col gap-6 py-4">
        <span className="sr-only">Loading notes…</span>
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
  if (notes.data.length === 0) {
    return (
      <div className="border-t py-6">
        <p className="font-medium">No notes yet.</p>
        <p className="text-muted-foreground">Add the first one above.</p>
      </div>
    )
  }
  return (
    <ul className="divide-y border-y">
      {notes.data.map((note) => (
        <li key={note.id} className="py-3 wrap-anywhere">
          {note.title}
        </li>
      ))}
    </ul>
  )
}
