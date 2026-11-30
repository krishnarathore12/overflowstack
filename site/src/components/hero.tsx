import { useCallback, useRef, useState } from 'react'

import { AgentPrompt } from '@/components/agent-prompt'
import { HeroWave } from '@/components/hero-wave'
import { cn } from '@/lib/utils'

export function Hero() {
  const [arrived, setArrived] = useState(false)
  const onArrive = useCallback(() => setArrived(true), [])
  const ground = useRef<HTMLDivElement>(null)

  return (
    <section id="top">
      <div className="relative flex h-[calc(100svh-4.25rem)] max-h-[56rem] min-h-[38rem] flex-col overflow-hidden">
        <HeroWave ground={ground} onArrive={onArrive} />
        <div className="relative z-10 mx-auto flex w-full max-w-4xl shrink-0 flex-col items-center px-5 pt-[clamp(2.5rem,9svh,6rem)] text-center md:px-8">
          <h1 className="text-[clamp(2rem,10.8vw,2.75rem)] sm:text-[clamp(2.75rem,7vw,5.5rem)] leading-[1.02] font-medium tracking-[-0.035em] text-balance">
            <span className="block">
              Review the{' '}
              <span className={cn('transition-colors duration-700 motion-reduce:transition-none', arrived && 'text-primary')}>
                proof
              </span>
              ,
            </span>
            <span className="block text-[#8d949b]">not the code.</span>
          </h1>
          <div className="mt-9 flex w-full justify-center">
            <div className="flex max-w-full flex-col items-stretch">
              <p className="flex items-end gap-2 pl-5 text-left text-xs text-primary sm:pl-7">
                <svg
                  aria-hidden="true"
                  viewBox="0 0 20 23"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-[23px] w-5 shrink-0"
                >
                  <path d="M3 23V9a4 4 0 0 1 4-4h12" />
                  <path d="m15 1 4 4-4 4" />
                </svg>
                <span className="mb-2.5">
                  <span className="max-sm:hidden">To get started, paste</span>
                  <span className="sm:hidden">Paste</span> this into your coding agent
                </span>
              </p>
              <AgentPrompt />
            </div>
          </div>
        </div>
        <div ref={ground} className="mt-10 min-h-[11rem] flex-1" />
      </div>
    </section>
  )
}
