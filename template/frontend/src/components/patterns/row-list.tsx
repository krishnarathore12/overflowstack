import { Separator } from '@/components/ui/separator'

export function RowList({ children }: { children: React.ReactNode }) {
  return (
    <ul
      data-slot="row-list"
      className="rounded-xl bg-card shadow-sm ring-1 ring-foreground/10"
    >
      {children}
    </ul>
  )
}

export function Row({ children }: { children: React.ReactNode }) {
  return (
    <li data-slot="row" className="group/row">
      <Separator className="group-first/row:hidden" />
      <div className="max-w-prose px-4 py-3 wrap-anywhere">{children}</div>
    </li>
  )
}
