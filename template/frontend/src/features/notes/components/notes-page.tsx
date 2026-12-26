import { PageHeader } from '@/components/patterns/page-header'

import { NoteFilter } from './note-filter'
import { NoteForm } from './note-form'
import { NoteList } from './note-list'

export function NotesPage() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Notes" />
      <NoteForm />
      <NoteFilter />
      <NoteList />
    </div>
  )
}
