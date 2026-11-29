export function Wordmark() {
  return (
    <a href="#top" className="inline-flex min-h-11 items-center gap-2.5 text-[1.0625rem] font-semibold tracking-[-0.01em]">
      <svg aria-hidden="true" viewBox="0 0 22 18" className="h-[18px] w-[22px] text-primary">
        <rect x="6" y="0" width="10" height="3.6" rx="1.8" fill="currentColor" />
        <rect x="3" y="7.2" width="16" height="3.6" rx="1.8" fill="currentColor" />
        <rect x="0" y="14.4" width="22" height="3.6" rx="1.8" fill="currentColor" />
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
