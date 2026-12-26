import { FieldDescription } from '@/components/ui/field'
import { cn } from '@/lib/utils'

export function Hint({ className, ...props }: React.ComponentProps<'p'>) {
  return (
    <FieldDescription
      data-slot="hint"
      className={cn('nth-last-2:mt-0', className)}
      {...props}
    />
  )
}
