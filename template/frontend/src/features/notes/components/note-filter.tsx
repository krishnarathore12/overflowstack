import { getRouteApi } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

const route = getRouteApi('/notes')

export function NoteFilter() {
  const { q } = route.useSearch()
  const navigate = route.useNavigate()

  return (
    <search>
      <form
        className="flex flex-col gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          const typed = new FormData(event.currentTarget).get('q')
          void navigate({
            search: { q: typeof typed === 'string' ? typed : '' },
          })
        }}
      >
        <Label htmlFor="note-filter">Find notes</Label>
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
      </form>
    </search>
  )
}
