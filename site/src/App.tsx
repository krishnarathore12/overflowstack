import { Hero } from '@/components/hero'
import { Checks, Failures, Moments, Proofs, SiteFooter, Skills, Start, Talk } from '@/components/sections'
import { SiteHeader } from '@/components/site-header'

function App() {
  return (
    <>
      <SiteHeader />
      <main>
        <Hero />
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
