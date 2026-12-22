import { Hero } from '@/components/hero'
import { Checks, Failures, Moments, SiteFooter, Skills, Start, Talk } from '@/components/sections'
import { SiteHeader } from '@/components/site-header'

function App() {
  return (
    <>
      <SiteHeader />
      <main>
        <Hero />
        <Moments />
        <Checks />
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
