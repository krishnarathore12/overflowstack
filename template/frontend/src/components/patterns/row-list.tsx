import { Separator } from '@/components/ui/separator'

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
      <div className="max-w-prose px-4 py-(--row-space) wrap-anywhere in-data-[slot=card]:px-0">
        {children}
      </div>
    </li>
  )
}
