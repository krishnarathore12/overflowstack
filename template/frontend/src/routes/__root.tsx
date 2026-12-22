import { createRootRoute, Link, Outlet } from '@tanstack/react-router'

export const Route = createRootRoute({
  component: Layout,
})

function Layout() {
  return (
    <>
      <header className="border-b">
        <div className="mx-auto flex max-w-2xl flex-wrap items-baseline gap-x-6 gap-y-1 px-6 py-4">
          <Link to="/" className="font-medium">
            {import.meta.env.VITE_APP_NAME}
          </Link>
          <nav aria-label="Main" className="flex flex-wrap gap-x-4 gap-y-1">
            <Link
              to="/notes"
              className="text-muted-foreground hover:text-foreground aria-[current=page]:text-foreground"
            >
              Notes
            </Link>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-2xl px-6 py-10">
        <Outlet />
      </main>
    </>
  )
}
