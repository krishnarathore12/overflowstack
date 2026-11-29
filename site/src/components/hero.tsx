import { useCallback, useRef, useState } from 'react'

import { HeroWave } from '@/components/hero-wave'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export function Hero() {
  const [arrived, setArrived] = useState(false)
  const onArrive = useCallback(() => setArrived(true), [])
  const ground = useRef<HTMLDivElement>(null)

  return (
    <section id="top">
      <div className="relative flex h-[calc(100svh-4.25rem)] max-h-[56rem] min-h-[38rem] flex-col overflow-hidden">
        <HeroWave ground={ground} onArrive={onArrive} />
        <div className="relative z-10 mx-auto flex max-w-4xl shrink-0 flex-col items-center px-5 pt-[clamp(2.5rem,9svh,6rem)] text-center md:px-8">
          <h1 className="text-[clamp(2.75rem,7vw,5.5rem)] leading-[1.02] font-medium tracking-[-0.035em] text-balance">
            <span className="block">
              Review the{' '}
              <span className={cn('transition-colors duration-700 motion-reduce:transition-none', arrived && 'text-primary')}>
                proof
              </span>
              ,
            </span>
            <span className="block text-[#8d949b]">not the code.</span>
          </h1>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
            <Button asChild size="lg" className="h-11 rounded-lg px-6 text-[0.9375rem] font-semibold">
              <a href="#start">Start a project</a>
            </Button>
            <Button asChild size="lg" variant="outline" className="h-11 rounded-lg px-5 text-[0.9375rem] font-semibold">
              <a href="#talk">Watch the talk</a>
            </Button>
          </div>
        </div>
        <div ref={ground} className="mt-10 min-h-[11rem] flex-1" />
      </div>
    </section>
  )
}
