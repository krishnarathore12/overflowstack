import { useId, useLayoutEffect, useRef } from 'react'

import { Button } from '@/components/ui/button'
import { FieldError } from '@/components/ui/field'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

export function RowList({ children }: { children: React.ReactNode }) {
  return (
    <ul
      data-slot="row-list"
      className="rounded-xl bg-card shadow-sm ring-1 ring-foreground/10 in-data-[slot=card]:rounded-none in-data-[slot=card]:bg-transparent in-data-[slot=card]:shadow-none in-data-[slot=card]:ring-0"
    >
      {children}
    </ul>
  )
}

type RowProps = {
  children: React.ReactNode
  actions?: React.ReactNode
  fresh?: boolean
  removed?: React.ReactNode
}

const CONTROLS = 'a[href], button'

function useFocusAcrossRemoval(isRemoved: boolean) {
  const cell = useRef<HTMLDivElement>(null)
  const wasRemoved = useRef(isRemoved)
  useLayoutEffect(() => {
    if (wasRemoved.current === isRemoved) {
      return
    }
    wasRemoved.current = isRemoved
    const place = cell.current
    const focused = document.activeElement
    const lost = focused === null || focused === document.body
    if (place === null || (!lost && !place.contains(focused))) {
      return
    }
    const next = [...place.querySelectorAll<HTMLElement>(CONTROLS)].find(
      (control) => control.closest('[inert]') === null,
    )
    next?.focus()
  }, [isRemoved])
  return cell
}

export function Row({ children, actions, fresh = false, removed }: RowProps) {
  const isRemoved =
    removed !== undefined && removed !== null && removed !== false
  const cell = useFocusAcrossRemoval(isRemoved)

  return (
    <li
      data-slot="row"
      data-fresh={fresh || undefined}
      data-removed={isRemoved || undefined}
      className={cn(
        'group/row grid grid-rows-[1fr]',
        fresh &&
          'transition-[grid-template-rows] duration-(--motion-panel) ease-(--ease-move) starting:grid-rows-[0fr]',
      )}
    >
      <div
        className={cn(
          'relative min-h-0 group-first/row:rounded-t-xl group-last/row:rounded-b-xl in-data-[slot=card]:-mx-(--card-spacing) in-data-[slot=card]:px-(--card-spacing)',
          'has-[[data-slot=open-link]:not([inert]_*)]:hover:bg-muted/50 has-[[data-slot=open-link]:focus-visible]:outline-2 has-[[data-slot=open-link]:focus-visible]:-outline-offset-2',
          'has-data-[slot=open-link]:[&_:is(a,button,input):not([data-slot=open-link])]:relative has-data-[slot=open-link]:[&_:is(a,button,input):not([data-slot=open-link])]:z-1',
          fresh &&
            'overflow-y-clip transition-[background-color] delay-(--motion-panel) duration-(--motion-tint) starting:bg-muted',
        )}
      >
        <Separator className="group-first/row:hidden" />
        <div ref={cell} className="grid grid-cols-1">
          <div
            inert={isRemoved}
            className={cn(
              'col-start-1 row-start-1 grid grid-cols-1 items-center',
              actions !== undefined && 'grid-cols-[minmax(0,1fr)_auto] gap-2',
              isRemoved && 'invisible',
            )}
          >
            <div className="max-w-prose px-4 py-(--row-space) tabular-nums wrap-anywhere in-data-[slot=card]:px-0">
              {children}
            </div>
            {actions !== undefined && (
              <div className="flex items-center gap-2 pe-4 in-data-[slot=card]:pe-0">
                {actions}
              </div>
            )}
          </div>
          {isRemoved && (
            <div className="col-start-1 row-start-1 self-center">{removed}</div>
          )}
        </div>
      </div>
    </li>
  )
}

type RemovedRowProps = {
  name: string
  onUndo: () => void
  busy?: boolean
  problem?: React.ReactNode
}

export function RemovedRow({
  name,
  onUndo,
  busy = false,
  problem,
}: RemovedRowProps) {
  const said = useId()
  return (
    <div
      data-slot="removed-row"
      className="flex flex-col gap-1 px-4 py-[calc(var(--row-space)-4px)] in-data-[slot=card]:px-0"
    >
      <div className="flex items-center justify-between gap-2">
        <p id={said} className="flex min-w-0 gap-1 text-muted-foreground">
          <span className="truncate">{name}</span>{' '}
          <span className="shrink-0">removed</span>
        </p>
        <Button
          variant="ghost"
          size="sm"
          aria-describedby={said}
          busy={busy}
          busyLabel={`Bringing back ${name}`}
          onClick={onUndo}
        >
          Undo
        </Button>
      </div>
      {problem !== undefined && <FieldError>{problem}</FieldError>}
    </div>
  )
}

const widths = ['h-3 w-2/3', 'h-3 w-1/2', 'h-3 w-3/5', 'h-3 w-2/5']

export function RowListLoading({
  rows,
  label,
}: {
  rows: number
  label: string
}) {
  return (
    <div
      data-slot="row-list-loading"
      className="animate-in delay-1000 duration-(--motion-menu) ease-(--ease-enter) fade-in fill-mode-both"
    >
      <output className="sr-only">{label}</output>
      <div aria-hidden>
        <RowList>
          {Array.from({ length: rows }, (_, index) => (
            <Row key={index}>
              <div className="flex h-lh items-center">
                <Skeleton className={widths[index % widths.length]} />
              </div>
            </Row>
          ))}
        </RowList>
      </div>
    </div>
  )
}
