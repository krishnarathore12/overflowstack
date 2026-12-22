import { Pause, Play } from 'lucide-react'
import { useState } from 'react'
import { siFastapi, siPostgresql, siPython, siReact, siRust, siTailwindcss, siTanstack, siTokio, siTypescript } from 'simple-icons'

import leanLogo from '@/assets/lean.svg'
import northernLightsPhone from '@/assets/northern-lights-phone.webp'
import northernLights from '@/assets/northern-lights.webp'
import { AgentPrompt } from '@/components/agent-prompt'

const tools = [siReact, siTypescript, siTailwindcss, siTanstack, siPython, siFastapi, siPostgresql, siRust, siTokio]

function TechnologyStrip() {
  const [paused, setPaused] = useState(false)
  const logos = (
    <>
      {tools.map(({ title, path }) => (
        <li key={title}>
          <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d={path} /></svg>
          {title}
        </li>
      ))}
      <li><img src={leanLogo} alt="Lean" className="h-[1.9em] w-auto brightness-0 invert-[72%]" /></li>
    </>
  )

  return (
    <div className="tech-strip">
      <div className="tech-track" data-paused={paused}>
        <ul aria-label="Technologies">{logos}</ul>
        <ul aria-hidden="true">{logos}</ul>
      </div>
      <button
        type="button"
        aria-label={paused ? 'Resume scrolling logos' : 'Pause scrolling logos'}
        onClick={() => setPaused(!paused)}
      >
        {paused ? <Play size={15} /> : <Pause size={15} />}
      </button>
    </div>
  )
}

export function Hero() {
  return (
    <section id="top" aria-labelledby="headline">
      <div className="hero">
        <picture className="northern-lights">
          <source media="(max-width: 519px)" srcSet={northernLightsPhone} />
          <img src={northernLights} alt="" fetchPriority="high" />
        </picture>
        <div className="shell hero-copy">
          <h1 id="headline">Make your agent<br /><span className="text-primary">prove it.</span></h1>
          <AgentPrompt />
        </div>
      </div>
      <TechnologyStrip />
    </section>
  )
}
