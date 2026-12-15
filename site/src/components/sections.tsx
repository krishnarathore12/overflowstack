import { ArrowDownIcon } from 'lucide-react'
import { type CSSProperties, Fragment, useState } from 'react'

import { Wordmark } from '@/components/site-header'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import {
  checks,
  layers,
  moments,
  repoUrl,
  startCommands,
  talkEmbed,
  talkThumbnail,
  talkUrl,
} from '@/data/site'
import { useCopy } from '@/lib/use-copy'

const heading = 'text-[clamp(1.75rem,3.4vw,2.5rem)] leading-[1.1] font-medium tracking-[-0.03em] text-balance'
const lede = 'mt-4 max-w-[36rem] text-muted-foreground text-pretty'
const shell = 'mx-auto max-w-6xl px-5 md:px-8'
const takeaways = [
  'Turn each correction into a check.',
  'Clean up old workarounds, because agents copy them.',
  'Review the evidence, not every line.',
]

function CheckGrid({ quick }: { quick: boolean }) {
  const shown = checks.filter((check) => check.quick === quick)
  return (
    <ul className="grid gap-px overflow-hidden rounded-2xl border bg-border md:grid-cols-2">
      {shown.map((check) => (
        <li
          key={check.name}
          className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-baseline gap-x-3 bg-card px-4 py-3.5 md:px-5"
        >
          <span aria-hidden="true" className="size-1.5 translate-y-[-2px] rounded-full bg-pass" />
          <div className="min-w-0">
            <p className="font-mono text-[0.8125rem]">{check.name}</p>
            <p className="mt-0.5 text-sm text-muted-foreground">{check.stops}</p>
          </div>
          <span className="font-mono text-[0.8125rem] text-muted-foreground tabular-nums">
            {check.seconds.toFixed(1)}s
          </span>
        </li>
      ))}
      {shown.length % 2 === 1 ? <li aria-hidden="true" className="hidden bg-card md:block" /> : null}
    </ul>
  )
}

function GroupHeading({ title, command }: { title: string; command: string }) {
  return (
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
      <h3 className="text-lg font-medium tracking-[-0.01em]">{title}</h3>
      <code className="font-mono text-[0.8125rem] text-primary">{command}</code>
    </div>
  )
}

export function Checks() {
  return (
    <section id="checks" className={`${shell} hidden py-20 sm:block md:py-28`}>
      <h2 className={heading}>Every correction is already a check</h2>
      <p className={lede}>
        The talk&rsquo;s main rule: when you correct an agent, do not write another instruction. Make it a lint rule, a
        type or a test. Here that is done 20 times, and each failure message tells the agent what to do next.
      </p>

      <div className="mt-12">
        <GroupHeading title="Every turn, every commit" command="make verify-fast" />
        <CheckGrid quick />
      </div>
      <div className="mt-10">
        <GroupHeading title="Added on every push" command="make verify" />
        <CheckGrid quick={false} />
      </div>
      <p className="mt-4 max-w-[44rem] text-sm text-muted-foreground">
        The quick run takes about two seconds after an edit and needs no database. It also runs the backend tests that
        can work without one, which makes 15. The full run takes about thirteen seconds. Times are from one run on an
        Apple-silicon Mac with warm caches.
      </p>
    </section>
  )
}

export function Moments() {
  return (
    <section id="when" className={`${shell} py-20 md:py-28`}>
      <h2 className={heading}>The agent writes, the agent verifies</h2>
      <p className={lede}>
        Nobody has to remember to run anything. The checks run by themselves at five moments, and the agent gets the
        result before a person ever looks.
      </p>
      <ol className="mt-12 grid gap-x-6 gap-y-10 md:grid-cols-5">
        {moments.map((moment, index) => (
          <li key={moment.when} className="relative border-t pt-5">
            <span
              aria-hidden="true"
              className="absolute -top-px left-0 h-px bg-primary"
              style={{ width: `${((index + 1) / moments.length) * 100}%` }}
            />
            <span className="text-sm text-primary tabular-nums">{index + 1}</span>
            <h3 className="mt-2 text-lg leading-snug font-medium tracking-[-0.01em]">{moment.when}</h3>
            <p className="mt-2 text-sm text-muted-foreground">{moment.what}</p>
            <p className="mt-3 font-mono text-xs text-foreground/80">{moment.runs}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

export function Talk() {
  const [playing, setPlaying] = useState(false)

  return (
    <section id="talk" className={`${shell} grid gap-x-12 gap-y-8 py-20 md:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] md:py-28`}>
      <div className="relative aspect-video self-start overflow-hidden rounded-2xl border bg-card">
        {playing ? (
          <iframe
            src={talkEmbed}
            title="All Code Is Slop (Except Mine), a talk by Lauren Tan"
            allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
            allowFullScreen
            className="absolute inset-0 h-full w-full"
          />
        ) : (
          <button
            type="button"
            onClick={() => setPlaying(true)}
            aria-label="Play the talk All Code Is Slop (Except Mine)"
            className="group absolute inset-0 h-full w-full cursor-pointer outline-none focus-visible:ring-3 focus-visible:ring-ring focus-visible:ring-inset"
          >
            <img
              src={talkThumbnail}
              alt=""
              loading="lazy"
              className="absolute inset-0 h-full w-full object-cover"
            />
            <span aria-hidden="true" className="absolute inset-0 bg-black/25 transition-colors group-hover:bg-black/10" />
            <span
              aria-hidden="true"
              className="absolute top-1/2 left-1/2 flex size-16 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-[0_0_0_10px_rgba(244,128,36,0.22)] transition-transform group-hover:scale-105 motion-reduce:transition-none"
            >
              <svg viewBox="0 0 12 12" className="size-5 translate-x-0.5">
                <path d="M2 1 L11 6 L2 11 Z" fill="currentColor" />
              </svg>
            </span>
            <span className="absolute right-3 bottom-3 rounded-md bg-black/80 px-2 py-0.5 text-xs font-medium tabular-nums">
              17:31
            </span>
          </button>
        )}
      </div>

      <div className="flex flex-col items-start">
        <h2 className={heading}>All Code Is Slop (Except Mine)</h2>
        <p className={lede}>
          Lauren Tan, known as poteto, on how her team came to trust code written by agents.
        </p>
        <ul className="mt-5 mb-6 flex flex-col gap-2 text-[0.9375rem]">
          {takeaways.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        <Button asChild variant="outline" className="mt-auto h-11 rounded-lg px-4 text-sm font-semibold sm:h-10">
          <a href={talkUrl}>Open it on YouTube</a>
        </Button>
      </div>
    </section>
  )
}

export function Pyramid() {
  return (
    <section id="pyramid" className={`${shell} py-20 md:py-28`}>
      <h2 className={heading}>Catch mistakes where it is cheapest</h2>
      <p className={lede}>
        The talk ranks five places to catch a mistake, from cheapest to most expensive. Most of the effort belongs at
        the top. overflowstack fills in the first four, so the last one has less to do.
      </p>
      <ol className="mt-12 flex flex-col items-center gap-1.5 sm:gap-2.5">
        {layers.map((layer, index) => (
          <li key={layer.place} className="flex w-full flex-col items-center gap-1.5 sm:gap-0">
            {index > 0 && <ArrowDownIcon aria-hidden="true" className="size-4 text-primary sm:hidden" />}
            <div
              style={{ '--narrow': `${100 - index * 5}%`, '--wide': `${100 - index * 9}%` } as CSSProperties}
              className="grid w-(--narrow) gap-x-8 gap-y-2 rounded-2xl border bg-card px-5 py-4 md:w-(--wide) md:grid-cols-[11rem_minmax(0,1fr)_minmax(0,1fr)] md:items-baseline md:px-6"
            >
              <h3 className="flex items-baseline gap-3 text-lg font-medium tracking-[-0.01em]">
                <span className="text-sm text-primary tabular-nums">{index + 1}</span>
                {layer.place}
              </h3>
              <p className="text-sm text-muted-foreground">{layer.talk}</p>
              <p className="hidden text-sm sm:block">{layer.here}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

export function Start() {
  const [copied, copy] = useCopy(startCommands.join('\n'))

  return (
    <section id="start" className={`${shell} py-20 md:py-28`}>
      <div className="mx-auto flex max-w-2xl flex-col items-center text-center">
        <h2 className={heading}>Start a project</h2>
        <div className="mt-8 w-full rounded-2xl border bg-card text-left">
          <div className="flex items-center justify-between gap-4 border-b py-2 pr-2 pl-3.5 max-[359px]:pl-3 sm:pl-5">
            <span className="text-sm text-muted-foreground">Terminal</span>
            <Button variant="ghost" onClick={copy} className="h-11 rounded-lg px-3 text-[0.8125rem] sm:h-9">
              {copied ? 'Copied' : 'Copy commands'}
            </Button>
          </div>
          <pre className="overflow-x-auto px-3.5 py-4 font-mono text-xs leading-6 whitespace-pre-wrap max-[359px]:px-3 sm:px-5 sm:text-[0.8125rem] sm:leading-7 sm:whitespace-pre">
            {startCommands.map((command) => (
              <div key={command} className="pl-[2ch] -indent-[2ch] sm:pl-0 sm:indent-0">
                <span className="text-primary select-none">$ </span>
                {command.split(' ').map((word, index) => (
                  <Fragment key={`${index}-${word}`}>
                    {index > 0 ? ' ' : null}
                    <span className="whitespace-nowrap">{word}</span>
                  </Fragment>
                ))}
              </div>
            ))}
          </pre>
        </div>
        <p className="mt-4 text-sm text-muted-foreground">
          You need git, make, uv, Node 26 with pnpm, jq,
          gitleaks and Postgres 17.
        </p>
        <Button asChild variant="outline" className="mt-8 h-11 rounded-lg px-6 text-[0.9375rem] font-semibold">
          <a href={repoUrl}>See the template on GitHub</a>
        </Button>
      </div>
    </section>
  )
}

export function SiteFooter() {
  return (
    <footer className={`${shell} pb-12`}>
      <Separator />
      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3 pt-8 text-sm text-muted-foreground">
        <Wordmark />
        <p className="max-w-[34rem]">
          Built with Copier, so <code className="font-mono text-[0.8125rem]">copier update</code> brings new checks to
          projects that already exist.
        </p>
      </div>
    </footer>
  )
}
