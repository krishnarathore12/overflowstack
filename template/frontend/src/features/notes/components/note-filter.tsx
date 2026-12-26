import { getRouteApi } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'
import { Field, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

const route = getRouteApi('/notes')

export function NoteFilter() {
  const { q } = route.useSearch()
  const navigate = route.useNavigate()

  return (
    <search>
      <form
        onSubmit={(event) => {
          event.preventDefault()
          const typed = new FormData(event.currentTarget).get('q')
          void navigate({
            search: { q: typeof typed === 'string' ? typed : '' },
          })
        }}
      >
        <Field>
          <FieldLabel htmlFor="note-filter">Find notes</FieldLabel>
          <div className="flex gap-2">
            <Input
              key={q}
              id="note-filter"
              name="q"
              type="search"
              maxLength={200}
              defaultValue={q}
            />
            <Button type="submit" variant="outline">
              Find
            </Button>
          </div>
        </Field>
      </form>
    </search>
  )
}
