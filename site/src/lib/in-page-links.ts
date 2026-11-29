function reloadedWithHash(): boolean {
  const [arrival] = performance.getEntriesByType('navigation')
  return arrival instanceof PerformanceNavigationTiming && arrival.type === 'reload' && window.location.hash !== ''
}

function sectionFor(event: MouseEvent): HTMLElement | null {
  if (event.defaultPrevented || event.button !== 0) return null
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return null
  const link = event.target instanceof Element ? event.target.closest('a[href^="#"]') : null
  const id = link?.getAttribute('href')?.slice(1)
  return id ? document.getElementById(id) : null
}

export function keepInPageLinksOutOfTheAddress(): void {
  if (reloadedWithHash()) {
    history.replaceState(null, '', window.location.pathname + window.location.search)
  }

  document.addEventListener('click', (event) => {
    const section = sectionFor(event)
    if (!section) return
    event.preventDefault()
    section.scrollIntoView()
    if (!section.hasAttribute('tabindex')) section.tabIndex = -1
    section.focus({ preventScroll: true })
  })
}
