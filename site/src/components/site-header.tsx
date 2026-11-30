export function Wordmark() {
  return (
    <a href="#top" className="inline-flex min-h-11 items-center gap-2.5 text-[1.0625rem] font-semibold tracking-[-0.01em]">
      <svg aria-hidden="true" viewBox="0 0 24 24" className="size-[22px]">
        <rect width="24" height="24" rx="6.2" className="fill-primary" />
        <g transform="translate(4.1 6.25) scale(0.72)" className="fill-background">
          <rect x="7" y="14.4" width="13" height="3.6" />
          <rect x="7" y="14.4" width="13" height="3.6" transform="rotate(-30 0 16.2)" />
          <rect x="7" y="14.4" width="13" height="3.6" transform="rotate(-60 0 16.2)" />
        </g>
      </svg>
      overflowstack
    </a>
  )
}

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-20 bg-background/75 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-center px-5 py-3 md:px-8">
        <Wordmark />
      </div>
    </header>
  )
}
