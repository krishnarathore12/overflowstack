import { createRootRoute, Outlet } from '@tanstack/react-router'

import { AppHeader, AppHeaderLink } from '@/components/patterns/app-header'

export const Route = createRootRoute({
  component: Layout,
})

function Layout() {
  return (
    <>
      <AppHeader name={import.meta.env.VITE_APP_NAME}>
        <AppHeaderLink to="/notes">Notes</AppHeaderLink>
      </AppHeader>
      <main className="mx-auto max-w-5xl px-6 py-10">
        <Outlet />
      </main>
    </>
  )
}
