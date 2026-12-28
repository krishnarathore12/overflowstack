import { Separator } from '@/components/ui/separator'

export function RowList({ children }: { children: React.ReactNode }) {
  return (
    <div data-slot="row-list">
      <ul>{children}</ul>
      <Separator />
    </div>
  )
}

export function Row({ children }: { children: React.ReactNode }) {
  return (
    <li data-slot="row">
      <Separator />
      <div className="max-w-prose py-3 wrap-anywhere">{children}</div>
    </li>
  )
}
