import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

import { NoteForm } from './note-form'
import { NoteList } from './note-list'

export function NotesPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1>Notes</h1>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <NoteForm />
        <NoteList />
      </CardContent>
    </Card>
  )
}
