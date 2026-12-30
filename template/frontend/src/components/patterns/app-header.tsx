import { Link, type LinkProps } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'

type AppHeaderProps = {
  name: string
  children: React.ReactNode
}

export function AppHeader({ name, children }: AppHeaderProps) {
  return (
    <header className="border-b bg-card">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-6 py-3">
        <Link to="/" className="font-medium">
          {name}
        </Link>
        <nav aria-label="Main" className="flex flex-wrap gap-1">
          {children}
        </nav>
      </div>
    </header>
  )
}

type AppHeaderLinkProps = {
  to: NonNullable<LinkProps['to']>
  children: React.ReactNode
}

export function AppHeaderLink({ to, children }: AppHeaderLinkProps) {
  return (
    <Button
      asChild
      variant="ghost"
      className="text-muted-foreground aria-[current=page]:bg-muted aria-[current=page]:text-foreground"
    >
      <Link to={to}>{children}</Link>
    </Button>
  )
}
