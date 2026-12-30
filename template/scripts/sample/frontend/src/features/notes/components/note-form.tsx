import { zodResolver } from '@hookform/resolvers/zod'
import { useNavigate } from '@tanstack/react-router'
import { useForm } from 'react-hook-form'

import { Plus } from '@/components/icons'
import { RequestId } from '@/components/request-id'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

import { useCreateNote } from '../hooks'
import { noteCreateSchema, type NoteCreate } from '../schema'

export function NoteForm() {
  const createNote = useCreateNote()
  const navigate = useNavigate()
  const form = useForm<NoteCreate>({
    resolver: zodResolver(noteCreateSchema),
    defaultValues: { title: '' },
  })
  const titleError = form.formState.errors.title?.message
  const invalid = titleError !== undefined
  const message =
    titleError ?? (createNote.isError ? 'Could not save the note.' : undefined)

  const submit = form.handleSubmit((values) => {
    createNote.mutate(values, {
      onSuccess: () => {
        form.reset()
        void navigate({ to: '/notes' })
      },
    })
  })

  return (
    <form
      noValidate
      onSubmit={(event) => {
        void submit(event)
      }}
    >
      <Field data-invalid={invalid}>
        <FieldLabel htmlFor="note-title">Title</FieldLabel>
        <div className="flex gap-2">
          <Input
            id="note-title"
            aria-invalid={invalid}
            aria-describedby={
              message === undefined ? undefined : 'note-title-error'
            }
            {...form.register('title')}
          />
          <Button type="submit" disabled={createNote.isPending}>
            <Plus data-icon="inline-start" />
            Add note
          </Button>
        </div>
        <FieldError id="note-title-error">{message}</FieldError>
        <RequestId error={createNote.error} />
      </Field>
    </form>
  )
}
