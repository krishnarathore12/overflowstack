import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'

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

export function Row({ children }: { children: React.ReactNode }) {
  return (
    <li data-slot="row" className="group/row">
      <Separator className="group-first/row:hidden" />
      <div className="max-w-prose px-4 py-3 tabular-nums wrap-anywhere in-data-[slot=card]:px-0">
        {children}
      </div>
    </li>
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
