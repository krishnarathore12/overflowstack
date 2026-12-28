import { expect, test } from 'vitest'

import { noteCreateSchema, notesSearchSchema } from './schema'

const accepted = [
  'Buy milk',
  'x',
  'a'.repeat(200),
  '\u{1F600}'.repeat(200),
  '\uFEFF',
  '\u180E',
]
const refused = [
  '',
  '   ',
  '\t\n',
  '\u0085',
  '\u00A0\u3000',
  'a'.repeat(201),
  '\u{1F600}'.repeat(201),
  'nul\0inside',
]

test.each(accepted)('the form accepts %j, as the API does', (title) => {
  expect(noteCreateSchema.parse({ title })).toEqual({ title })
})

test.each(refused)('the form refuses %j, as the API does', (title) => {
  expect(noteCreateSchema.safeParse({ title }).success).toBe(false)
})

test('blank characters around a title are removed', () => {
  expect(noteCreateSchema.parse({ title: '\u0085 Buy  milk\u3000\n' })).toEqual(
    { title: 'Buy  milk' },
  )
})

test('a filter the API would refuse is dropped from the address', () => {
  expect(notesSearchSchema.parse({ q: 'nul\0' })).toEqual({ page: 1, q: '' })
})
