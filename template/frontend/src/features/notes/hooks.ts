import {
  keepPreviousData,
  useMutation,
  useMutationState,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { createNote, listNotes, removeNote, restoreNote } from './api'
import type { NotesSearch } from './schema'

const notesKey = ['notes'] as const
const addingKey = ['add-note'] as const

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
    mutationKey: addingKey,
    mutationFn: createNote,
    gcTime: 0,
    onSuccess: async () => {
      await queryClient.cancelQueries({ queryKey: notesKey })
      void queryClient.invalidateQueries({ queryKey: notesKey })
    },
  })
}

function idOf(saved: unknown): number | undefined {
  return typeof saved === 'object' &&
    saved !== null &&
    'id' in saved &&
    typeof saved.id === 'number'
    ? saved.id
    : undefined
}

export function useJustAddedNote(): number | undefined {
  return useMutationState({
    filters: { mutationKey: addingKey, status: 'success' },
    select: (mutation) => idOf(mutation.state.data),
  }).at(-1)
}

function useChangeToNote<Answer>(change: (id: number) => Promise<Answer>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: notesKey,
        refetchType: 'none',
      }),
  })
}

export function useRemoveNote() {
  return useChangeToNote(removeNote)
}

export function useRestoreNote() {
  return useChangeToNote(restoreNote)
}
