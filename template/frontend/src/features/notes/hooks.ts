import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { createNote, listNotes } from './api'
import type { NotesSearch } from './schema'

const notesKey = ['notes'] as const

export function useNotes(search: NotesSearch) {
  return useQuery({
    queryKey: [...notesKey, search],
    queryFn: () => listNotes(search),
    placeholderData: keepPreviousData,
  })
}

export function useCreateNote() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createNote,
    onSuccess: async () => {
      await queryClient.cancelQueries({ queryKey: notesKey })
      await queryClient.invalidateQueries({ queryKey: notesKey })
    },
  })
}
