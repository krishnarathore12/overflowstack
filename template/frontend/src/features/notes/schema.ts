import { z } from 'zod'

import type { components } from '@/lib/api/schema'

export type Note = components['schemas']['NoteRead']
export type NoteCreate = components['schemas']['NoteCreate']

const TITLE_MAX_LENGTH = 200

export const noteCreateSchema = z.object({
  title: z
    .string()
    .trim()
    .min(1, 'Title is required')
    .max(
      TITLE_MAX_LENGTH,
      `Title must be at most ${TITLE_MAX_LENGTH} characters`,
    ),
}) satisfies z.ZodType<NoteCreate>
