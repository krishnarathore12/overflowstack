import { NoteFilter } from './note-filter'
import { NoteForm } from './note-form'
import { NoteList } from './note-list'

export function NotesPage() {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-3xl font-semibold tracking-tight">Notes</h1>
      <NoteForm />
      <NoteFilter />
      <NoteList />
    </div>
  )
}
