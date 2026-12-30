import { getRouteApi } from '@tanstack/react-router'

import { Search } from '@/components/icons'
import { Button } from '@/components/ui/button'
import { Field, FieldLabel } from '@/components/ui/field'
import {
  InputGroup,
  InputGroupAddon,
  InputGroupInput,
} from '@/components/ui/input-group'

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
            <InputGroup>
              <InputGroupInput
                key={q}
                id="note-filter"
                name="q"
                type="search"
                maxLength={200}
                defaultValue={q}
              />
              <InputGroupAddon>
                <Search />
              </InputGroupAddon>
            </InputGroup>
            <Button type="submit" variant="outline">
              Find
            </Button>
          </div>
        </Field>
      </form>
    </search>
  )
}
