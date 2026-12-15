import { NotesPage } from '@/features/notes'

export function App() {
  return (
    <>
      <header className="border-b">
        <p className="mx-auto max-w-2xl px-6 py-4 font-medium">
          {import.meta.env.VITE_APP_NAME}
        </p>
      </header>
      <main className="mx-auto max-w-2xl px-6 py-10">
        <NotesPage />
      </main>
    </>
  )
}
