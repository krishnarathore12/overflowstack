import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

import { useCreateNote } from '../hooks'
import { noteCreateSchema, type NoteCreate } from '../schema'

export function NoteForm() {
  const createNote = useCreateNote()
  const form = useForm<NoteCreate>({
    resolver: zodResolver(noteCreateSchema),
    defaultValues: { title: '' },
  })
  const titleError = form.formState.errors.title?.message

  const submit = form.handleSubmit((values) => {
    createNote.mutate(values, {
      onSuccess: () => {
        form.reset()
      },
    })
  })

  return (
    <form
      noValidate
      className="flex flex-col gap-2"
      onSubmit={(event) => {
        void submit(event)
      }}
    >
      <Label htmlFor="note-title">Title</Label>
      <div className="flex gap-2">
        <Input
          id="note-title"
          aria-invalid={titleError !== undefined}
          aria-describedby="note-title-error"
          {...form.register('title')}
        />
        <Button type="submit" disabled={createNote.isPending}>
          Add note
        </Button>
      </div>
      <p
        id="note-title-error"
        role="alert"
        className="text-sm text-destructive"
      >
        {titleError ?? (createNote.isError ? 'Could not save the note.' : '')}
      </p>
    </form>
  )
}
