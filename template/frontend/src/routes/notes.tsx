import { createFileRoute, stripSearchParams } from '@tanstack/react-router'

import { NotesPage, notesSearchSchema } from '@/features/notes'

export const Route = createFileRoute('/notes')({
  validateSearch: notesSearchSchema,
  search: { middlewares: [stripSearchParams({ page: 1, q: '' })] },
  component: NotesPage,
})
