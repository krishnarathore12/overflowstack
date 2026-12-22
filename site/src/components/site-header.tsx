import { ArrowUpRight } from 'lucide-react'
import { siGithub } from 'simple-icons'

import { repoUrl } from '@/data/site'

export function Wordmark() {
  return (
    <a href="#top" className="inline-flex min-h-11 items-center gap-2.5 text-[1.25rem] font-semibold tracking-[-0.045em]">
      <img src="./favicon.svg" alt="" width="30" height="30" />
      overflowstack
    </a>
  )
}

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-20 bg-background/95 backdrop-blur-md">
      <div className="shell flex h-17 items-center justify-between md:h-20">
        <Wordmark />
        <a className="github" href={repoUrl}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path d={siGithub.path} />
          </svg>
          GitHub <ArrowUpRight size={15} className="hidden sm:block" />
        </a>
      </div>
    </header>
  )
}
