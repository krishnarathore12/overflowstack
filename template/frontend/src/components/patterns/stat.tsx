import { Hint } from '@/components/patterns/hint'

type StatProps = {
  label: React.ReactNode
  children: React.ReactNode
}

export function Stat({ label, children }: StatProps) {
  return (
    <div data-slot="stat" className="flex flex-col gap-1">
      <Hint>{label}</Hint>
      <p className="font-heading text-2xl font-semibold tracking-tight tabular-nums">
        {children}
      </p>
    </div>
  )
}
