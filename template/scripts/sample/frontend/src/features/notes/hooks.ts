import {
  keepPreviousData,
  useMutation,
  useMutationState,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { createNote, listNotes, removeNote, restoreNote } from './api'
import { type NoteChange, noteChangeSchema, type NotesSearch } from './schema'

const notesKey = ['notes'] as const
const addingKey = ['add-note'] as const
const changingKey = ['change-note'] as const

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

export function useChangeNote() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationKey: changingKey,
    mutationFn: async ({ id, removed }: NoteChange) => {
      await (removed ? removeNote(id) : restoreNote(id))
    },
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: notesKey,
        refetchType: 'none',
      }),
  })
}

export function useRemovedNotes(): Set<number> {
  const changes = useMutationState({
    filters: { mutationKey: changingKey, status: 'success' },
    select: (mutation) => noteChangeSchema.parse(mutation.state.variables),
  })
  const latest = new Map(changes.map(({ id, removed }) => [id, removed]))
  return new Set([...latest.keys()].filter((id) => latest.get(id)))
}
