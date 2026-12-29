import { siGithub } from 'simple-icons'

import { repoUrl } from '@/data/site'

export function SiteHeader() {
  return (
    <header className="masthead">
      <a className="wordmark" href="./">
        <Mark />
        overflowstack
      </a>
      <a className="github" href={repoUrl} aria-label="overflowstack on GitHub">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path d={siGithub.path} />
        </svg>
      </a>
    </header>
  )
}

function Mark() {
  return (
    <svg width="34" height="34" viewBox="0 0 64 64" aria-hidden="true">
      <mask id="mark">
        <rect width="64" height="64" rx="15" fill="#fff" />
        <path d="M-3 50.0C-0.7 49.9 1.7 49.9 4 49.7C6.3 49.5 8.7 49.2 11 48.3C13.3 47.5 15.7 46.1 18 44.1C20.3 42.2 22.7 39.6 25 37.5C27.3 35.5 29.7 34.0 32 34.0C34.3 34.0 36.7 35.5 39 37.5C41.3 39.6 43.7 42.2 46 44.1C48.3 46.1 50.7 47.5 53 48.3C55.3 49.2 57.7 49.5 60 49.7C62.3 49.9 64.7 49.9 67 50.0M-3 37.5C-0.7 37.4 1.7 37.4 4 37.2C6.3 37.0 8.7 36.7 11 35.8C13.3 35.0 15.7 33.6 18 31.6C20.3 29.7 22.7 27.1 25 25.0C27.3 23.0 29.7 21.5 32 21.5C34.3 21.5 36.7 23.0 39 25.0C41.3 27.1 43.7 29.7 46 31.6C48.3 33.6 50.7 35.0 53 35.8C55.3 36.7 57.7 37.0 60 37.2C62.3 37.4 64.7 37.4 67 37.5M-3 25.0C-0.7 24.9 1.7 24.9 4 24.7C6.3 24.5 8.7 24.2 11 23.3C13.3 22.5 15.7 21.1 18 19.1C20.3 17.2 22.7 14.6 25 12.5C27.3 10.5 29.7 9.0 32 9.0C34.3 9.0 36.7 10.5 39 12.5C41.3 14.6 43.7 17.2 46 19.1C48.3 21.1 50.7 22.5 53 23.3C55.3 24.2 57.7 24.5 60 24.7C62.3 24.9 64.7 24.9 67 25.0" fill="none" stroke="#000" strokeWidth="4.6" />
      </mask>
      <rect width="64" height="64" rx="15" fill="currentColor" mask="url(#mark)" />
    </svg>
  )
}
