import { createLink } from '@tanstack/react-router'

import { cn } from '@/lib/utils'

export const OpenLink = createLink(
  ({ className, children, ...props }: React.ComponentProps<'a'>) => (
    <a
      data-slot="open-link"
      className={cn('outline-none after:absolute after:inset-0', className)}
      {...props}
    >
      {children}
    </a>
  ),
)
