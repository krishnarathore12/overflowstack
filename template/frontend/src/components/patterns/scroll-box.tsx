import { cn } from '@/lib/utils'

export function ScrollBox({
  label,
  className,
  ...props
}: React.ComponentProps<'section'> & { label: string }) {
  return (
    <section
      data-slot="scroll-box"
      aria-label={label}
      className={cn(
        'max-h-80 scroll-fade overflow-y-auto overscroll-contain rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:mask-none',
        className,
      )}
      {...props}
    />
  )
}
