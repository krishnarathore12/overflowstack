import { z } from 'zod'

import type { components } from '@/lib/api/schema'
import { hasNoNul, trimmed } from '@/lib/text'

export type Note = components['schemas']['NoteRead']
export type NoteCreate = components['schemas']['NoteCreate']
export type NotePage = components['schemas']['NotePage']

const TITLE_MAX_LENGTH = 200
const LAST_PAGE_ALLOWED = 10_000

export const noteCreateSchema = z.object({
  title: z
    .string()
    .overwrite(trimmed)
    .min(1, 'Title is required')
    .max(
      TITLE_MAX_LENGTH,
      `Title must be at most ${TITLE_MAX_LENGTH} characters`,
    )
    .refine(hasNoNul, 'Title contains a character that cannot be saved'),
}) satisfies z.ZodType<NoteCreate>

export const noteChangeSchema = z.object({
  id: z.number(),
  removed: z.boolean(),
})

export type NoteChange = z.output<typeof noteChangeSchema>

export const notesSearchSchema = z.object({
  page: z.int().min(1).max(LAST_PAGE_ALLOWED).default(1).catch(1),
  q: z.coerce
    .string()
    .overwrite(trimmed)
    .max(TITLE_MAX_LENGTH)
    .refine(hasNoNul)
    .default('')
    .catch(''),
})

export type NotesSearch = z.output<typeof notesSearchSchema>
