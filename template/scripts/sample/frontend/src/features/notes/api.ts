import { api } from '@/lib/api/client'

import type { Note, NoteCreate, NotePage, NotesSearch } from './schema'

export async function listNotes(search: NotesSearch): Promise<NotePage> {
  const { data } = await api.GET('/api/notes', { params: { query: search } })
  if (data === undefined) {
    throw new Error('The server did not return the notes')
  }
  return data
}

export async function createNote(body: NoteCreate): Promise<Note> {
  const { data } = await api.POST('/api/notes', { body })
  if (data === undefined) {
    throw new Error('The server did not save the note')
  }
  return data
}

export async function removeNote(id: number): Promise<void> {
  await api.DELETE('/api/notes/{note_id}', {
    params: { path: { note_id: id } },
  })
}

export async function restoreNote(id: number): Promise<Note> {
  const { data } = await api.POST('/api/notes/{note_id}/restore', {
    params: { path: { note_id: id } },
  })
  if (data === undefined) {
    throw new Error('The server did not bring the note back')
  }
  return data
}
