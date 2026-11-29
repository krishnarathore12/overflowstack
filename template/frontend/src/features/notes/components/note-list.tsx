import { useNotes } from '../hooks'

export function NoteList() {
  const notes = useNotes()

  if (notes.isPending) {
    return <p>Loading notes…</p>
  }
  if (notes.isError) {
    return <p role="alert">Could not load notes.</p>
  }
  if (notes.data.length === 0) {
    return <p>No notes yet.</p>
  }
  return (
    <ul className="flex flex-col gap-1">
      {notes.data.map((note) => (
        <li key={note.id} className="rounded-md border px-3 py-2">
          {note.title}
        </li>
      ))}
    </ul>
  )
}
