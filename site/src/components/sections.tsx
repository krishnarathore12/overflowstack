import { ArrowUp, ArrowUpRight, Braces, ChevronDown, Compass, Palette, Eye, PanelsTopLeft, Play, ShieldCheck, Sigma, Terminal } from 'lucide-react'
import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'

import { HeroWave } from '@/components/hero-wave'
import { Wordmark } from '@/components/site-header'
import { CopyButton } from '@/components/copy-button'
import { Facts } from '@/components/facts'
import { backends, claim, failure, moments, repoUrl, startCommands, talkEmbed, talkUrl } from '@/data/site'

export function Moments() {
  return (
    <section id="when" className="shell block-section">
      <h2>From first edit to deploying.</h2>
      <ol className="mt-12 grid gap-x-4 gap-y-8 md:grid-cols-5 lg:gap-x-6">
        {moments.map((moment, index) => (
          <li key={moment.when} className="relative flex flex-col border-t pt-6">
            <span
              aria-hidden="true"
              className="absolute -top-px left-0 h-px bg-primary"
              style={{ width: `${((index + 1) / moments.length) * 100}%` }}
            />
            <span className="font-mono text-sm text-primary">{index + 1}</span>
            <h3 className="mt-3 text-lg leading-snug font-semibold tracking-[-0.01em]">{moment.when}</h3>
            <p className="mt-2 text-sm text-muted-foreground">{moment.what}</p>
            <code className="mt-auto pt-3 font-mono text-xs text-foreground/80">{moment.runs}</code>
          </li>
        ))}
      </ol>
    </section>
  )
}

const testsWithoutPostgres = {
  name: 'backend-tests-fast',
  stops: 'Backend regressions that tests can catch without Postgres',
  seconds: null,
}

export function Checks() {
  const [quick, setQuick] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const [chosen, setChosen] = useState(0)
  const { checks } = backends[chosen]
  const fastChecks = [...checks.filter((check) => check.quick), testsWithoutPostgres]
  const run = quick ? fastChecks : checks
  const shown = expanded ? run : run.slice(0, 6)

  function toggleChecks(button: HTMLButtonElement) {
    if (!expanded) {
      setExpanded(true)
      return
    }

    const top = button.getBoundingClientRect().top
    flushSync(() => setExpanded(false))
    window.scrollBy({ top: button.getBoundingClientRect().top - top, behavior: 'instant' })
  }

  return (
    <section id="checks" className="shell block-section">
      <h2>What gets checked?</h2>
      <p className="description">
        Run <code>{quick ? 'make verify-fast' : 'make verify'}</code> to {quick
          ? 'check a change locally without starting Postgres.'
          : 'test the full stack, including migrations, API contracts, and browser flows.'}
      </p>
      <div className="switches">
        <div className="switch" role="group" aria-label="Backend">
        {backends.map(({ name }, index) => (
          <button key={name} type="button" aria-pressed={chosen === index} onClick={() => {
            setChosen(index)
            setExpanded(false)
          }}>
            {name}
          </button>
        ))}
      </div>
        <div className="switch" role="group" aria-label="Run">
        {[false, true].map((fast) => (
          <button key={String(fast)} type="button" aria-pressed={quick === fast} onClick={() => {
            setQuick(fast)
            setExpanded(false)
          }}>
            {fast ? 'Quick run' : 'Full run'} <span>{fast ? fastChecks.length : checks.length}</span>
          </button>
        ))}
      </div>
      </div>
      <ul id="check-list" className="checks" aria-live="polite">
        {shown.map(({ name, stops, seconds }) => (
          <li key={name}>
            <code>{name}</code>
            <span>{stops}</span>
            <span className="duration">{seconds === null ? '—' : seconds.toFixed(1) + 's'}</span>
          </li>
        ))}
      </ul>
      <button
        type="button"
        className="disclosure"
        aria-controls="check-list"
        aria-expanded={expanded}
        onClick={(event) => toggleChecks(event.currentTarget)}
      >
        {expanded ? 'Show fewer checks' : `Show all ${run.length} checks`} <ChevronDown size={16} />
      </button>
    </section>
  )
}

const tones = { bad: 'text-red-400', good: 'text-primary', quiet: 'text-muted-foreground', plain: 'text-foreground/80' }

const proofFacts = [
  { title: 'You own the claim.', detail: 'It is one sentence you can read, next to its exact meaning in Lean. An agent writes the proof, and cannot edit the claim.' },
  { title: 'Every input, not a sample.', detail: 'A test tries some numbers. A proof covers all of them, and shows that the rule never crashes.' },
  { title: 'Only your rules are proved.', detail: 'The proof is about a Lean translation of your Rust rules, made by Hax. That translation is trusted. The rest of the app is tested.' },
]

export function Proofs() {
  return (
    <section id="proofs" className="shell block-section">
      <h2>Choose Rust, and prove your rules.</h2>
      <p className="description">
        The backend can be Python or Rust. With Rust, you can also have Lean prove rules about money, limits or permissions.
      </p>
      <div className="console mt-10">
        <div className="console-bar"><Terminal size={17} /> {claim.file}</div>
        <pre className="overflow-x-auto p-5 font-mono text-xs leading-6 sm:text-sm sm:leading-7" tabIndex={0}>
          {claim.lines.map(({ text, tone }) => (
            <span key={text} className={'block ' + tones[tone]}>{text}</span>
          ))}
        </pre>
      </div>
      <Facts facts={proofFacts} />
    </section>
  )
}

const answers = [
  { title: 'Every request has an ID.', detail: 'The error screen shows it, and the backend logs its route, status, time and query count.' },
  { title: 'One command finds it.', detail: 'make logs request=<id> shows that request alone, without the library noise.' },
  { title: 'Every folder has its own database.', detail: 'Agents can work side by side without touching each other’s ports or data.' },
]

export function Failures() {
  return (
    <section id="failures" className="shell block-section">
      <h2>See what broke, and where.</h2>
      <p className="description">
        A failed browser test also shows what the backend did, so your agent gets the line to fix.
      </p>
      <div className="console mt-10">
        <div className="console-bar"><Terminal size={17} /> {failure.command}</div>
        <pre className="overflow-x-auto p-5 font-mono text-xs leading-6 sm:text-sm sm:leading-7" tabIndex={0}>
          {failure.lines.map(({ text, tone }) => (
            <span key={text} className={'block ' + tones[tone]}>{text}</span>
          ))}
        </pre>
      </div>
      <Facts facts={answers} />
    </section>
  )
}

const skills = [
  { name: 'product-ux', Icon: Compass, description: 'Find out who opens a page and what they decide there. Write it on one page before anything is built.' },
  { name: 'design-system', Icon: Palette, description: 'Agree on a look with you before the first screen. Screens then use only that, so a change happens in one place.' },
  { name: 'design-taste', Icon: Eye, description: 'Apply fifteen design rules to every look and screen. Change them, or add your own by saying “learn from this”.' },
  { name: 'add-check', Icon: ShieldCheck, description: 'Turn a repeated mistake into a check. Plant the mistake to prove the check catches it.' },
  { name: 'build-feature', Icon: Braces, description: 'Build the screen with made-up data, wait for your approval, then add the database, API and tests.' },
  { name: 'review-ui', Icon: PanelsTopLeft, description: 'Compare the finished screen with the one you approved, and catch visual issues that automated rules miss.' },
  { name: 'prove', folder: '{% if proofs %}prove{% endif %}', Icon: Sigma, description: 'Rust and Lean only. Take a business rule from one plain sentence to a proof.' },
]

export function Skills() {
  return (
    <section id="skills" className="shell block-section">
      <h2>Seven skills for Claude Code and Codex.</h2>
      <ul className="mt-12 grid gap-10 md:grid-cols-2 lg:grid-cols-4">
        {skills.map(({ name, folder = name, Icon, description }) => (
          <li key={name}>
            <Icon size={28} strokeWidth={1.6} className="mb-5 text-primary" />
            <a
              href={repoUrl + '/tree/main/template/.claude/skills/' + encodeURIComponent(folder)}
              className="inline-flex items-center gap-2 font-mono text-lg hover:text-primary"
            >
              {name} <ArrowUpRight className="text-muted-foreground" size={16} />
            </a>
            <p className="mt-3 max-w-sm text-muted-foreground">{description}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function Talk() {
  const [playing, setPlaying] = useState(false)
  return (
    <section id="talk" className="shell block-section">
      <h2>Catch mistakes early.</h2>
      <div className="video">
        {playing ? (
          <iframe
            src={talkEmbed}
            title="All Code Is Slop (Except Mine), a talk by Lauren Tan"
            allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
            allowFullScreen
            className="size-full"
          />
        ) : (
          <button type="button" onClick={() => setPlaying(true)} aria-label="Play All Code Is Slop (Except Mine)">
            <span className="play"><Play fill="currentColor" className="size-[36%]" /></span>
            <span className="absolute right-4 bottom-4 rounded bg-black/75 px-1.5 py-0.5 font-mono text-xs">17:31</span>
          </button>
        )}
      </div>
      <a className="mt-4 inline-flex items-center gap-2 text-sm hover:text-primary" href={talkUrl}>
        Watch Lauren Tan’s talk on YouTube <ArrowUpRight size={16} />
      </a>
    </section>
  )
}

export function Start() {
  const ground = useRef<HTMLDivElement>(null)

  return (
    <section id="start" className="relative isolate overflow-hidden">
      <HeroWave ground={ground} />
      <div className="shell relative z-10 pt-22 text-center">
        <h2>Start a project.</h2>
        <p className="mx-auto mt-4 max-w-lg text-muted-foreground">
          Have Git, make, uv, Node 26 with pnpm, jq, gitleaks, and Postgres 17 ready, plus Rust if you choose it. Then run these commands. The first one asks about the backend.
        </p>
        <div className="console mx-auto mt-8 max-w-2xl text-left">
          <div className="console-bar">
            <Terminal size={17} /> Terminal
            <CopyButton text={startCommands.join('\n')} label="Copy commands" variant="ghost" className="ml-auto h-10" />
          </div>
          <div className="grid gap-2 p-5 font-mono text-sm">
            {startCommands.map((command) => (
              <div key={command} className="flex gap-3">
                <span className="text-primary select-none">$</span>
                <code className="min-w-0 wrap-anywhere">{command}</code>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div ref={ground} className="mt-12 h-48 sm:h-64" />
    </section>
  )
}

export function SiteFooter() {
  return (
    <footer className="shell flex flex-wrap items-center justify-between gap-4 py-8">
      <Wordmark />
      <div className="flex items-center gap-6 text-sm text-muted-foreground">
        <a href={repoUrl}>GitHub</a>
        <a href="#top" className="inline-flex items-center gap-1">Back to top <ArrowUp size={15} /></a>
      </div>
    </footer>
  )
}
