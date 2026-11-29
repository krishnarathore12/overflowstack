import { Hero } from '@/components/hero'
import { Checks, Moments, Pyramid, SiteFooter, Start, Talk } from '@/components/sections'
import { SiteHeader } from '@/components/site-header'

function App() {
  return (
    <>
      <SiteHeader />
      <main>
        <Hero />
        <Talk />
        <Pyramid />
        <Checks />
        <Moments />
        <Start />
      </main>
      <SiteFooter />
    </>
  )
}

export default App
