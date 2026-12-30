import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

import { z } from 'zod'

export type Place = {
  rule: string
  where: string
  page: string
  number: number
  text: string
}

const FILE = fileURLToPath(new URL('../accepted.json', import.meta.url))
const entriesSchema = z.array(
  z.object({
    rule: z.string(),
    where: z.string(),
    page: z.string().default(''),
    number: z.number().default(1),
    reason: z.string().min(1),
    date: z.string().min(1),
  }),
)

export function isAccepted({ rule, where, page, number }: Place): boolean {
  const text = existsSync(FILE) ? readFileSync(FILE, 'utf8').trim() : ''
  const entries = text === '' ? [] : entriesSchema.parse(JSON.parse(text))
  return entries.some(
    (entry) =>
      entry.rule === rule &&
      entry.where === where &&
      entry.page === page &&
      entry.number === number,
  )
}
