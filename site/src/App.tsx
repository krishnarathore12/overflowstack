import { Hero } from '@/components/hero'
import { Checks, Failures, Moments, Proofs, SiteFooter, Skills, Start, Talk } from '@/components/sections'
import { ScreenFirst } from '@/components/screen-first'
import { SiteHeader } from '@/components/site-header'

function App() {
  return (
    <>
      <SiteHeader />
      <main>
        <Hero />
        <ScreenFirst />
        <Moments />
        <Checks />
        <Proofs />
        <Failures />
        <Skills />
        <Talk />
        <Start />
      </main>
      <SiteFooter />
    </>
  )
}

export default App
