import { spawnSync } from 'node:child_process'
import {
  existsSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs'
import { join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

import { SHADCN_COMPONENTS } from './design-system.ts'

const frontend = fileURLToPath(new URL('.', import.meta.url))
const SOURCE = 'src'
const STYLES = 'src/index.css'
const KEPT_OUTSIDE_SOURCE = [
  'components.json',
  'package.json',
  'pnpm-lock.yaml',
]
const SHADCN = join(frontend, 'node_modules', '.bin', 'shadcn')
const NETWORK_TROUBLE =
  /ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|EAI_AGAIN|fetch failed|network|Request to \S+ failed/i
const NOISE =
  /^\s+at\s|^\s*(file|node):\/\/|Something went wrong|If the problem persists|try a previous version|npx shadcn@/
const SHADCN_NOTE = /Remember to [^\n]*/g
const MOST_SHOWN_LINES = 15

function say(line = ''): void {
  process.stdout.write(`${line}\n`)
}

function filesUnder(folder: string): string[] {
  const full = join(frontend, folder)
  if (!existsSync(full)) {
    return []
  }
  const found: string[] = []
  for (const entry of readdirSync(full, { withFileTypes: true })) {
    const path = `${folder}/${entry.name}`
    if (entry.isDirectory()) {
      found.push(...filesUnder(path))
    } else if (entry.isFile() && entry.name !== '.DS_Store') {
      found.push(path)
    }
  }
  return found.toSorted()
}

function snapshot(): Map<string, Buffer> {
  const paths = [...filesUnder(SOURCE), ...KEPT_OUTSIDE_SOURCE]
  const kept = new Map<string, Buffer>()
  for (const path of paths) {
    const full = join(frontend, path)
    if (existsSync(full)) {
      kept.set(path, readFileSync(full))
    }
  }
  return kept
}

function changed(path: string, before: Buffer): boolean {
  const full = join(frontend, path)
  return !existsSync(full) || !readFileSync(full).equals(before)
}

function restore(path: string, before: Buffer): void {
  writeFileSync(join(frontend, path), before)
}

function distance(a: string, b: string): number {
  let previous = Array.from({ length: b.length + 1 }, (_, index) => index)
  for (let i = 1; i <= a.length; i += 1) {
    const current = [i]
    for (let j = 1; j <= b.length; j += 1) {
      const swap = a[i - 1] === b[j - 1] ? 0 : 1
      current.push(
        Math.min(
          (previous[j] ?? 0) + 1,
          (current[j - 1] ?? 0) + 1,
          (previous[j - 1] ?? 0) + swap,
        ),
      )
    }
    previous = current
  }
  return previous[b.length] ?? 0
}

function closest(name: string): string | undefined {
  const scored = [...SHADCN_COMPONENTS]
    .map((known) => ({ known, score: distance(name, known) }))
    .filter(({ known, score }) => score <= 2 || known.startsWith(name))
    .toSorted((a, b) => a.score - b.score)
  return scored[0]?.known
}

function packages(text: string | undefined): Set<string> {
  if (text === undefined) {
    return new Set()
  }
  const parsed: unknown = JSON.parse(text)
  const names = new Set<string>()
  if (typeof parsed !== 'object' || parsed === null) {
    return names
  }
  for (const field of ['dependencies', 'devDependencies']) {
    const listed: unknown = Reflect.get(parsed, field)
    if (typeof listed === 'object' && listed !== null) {
      for (const name of Object.keys(listed)) {
        names.add(name)
      }
    }
  }
  return names
}

function tokens(css: string): Map<string, string> {
  const found = new Map<string, string>()
  const declaration = /(\.dark|:root|@theme[^{]*)\s*\{([^}]*)\}/g
  for (const [, block, body] of css.matchAll(declaration)) {
    for (const [, name, value] of (body ?? '').matchAll(
      /(--[\w-]+)\s*:\s*([^;]+);/g,
    )) {
      found.set(`${(block ?? '').trim()} ${name ?? ''}`, (value ?? '').trim())
    }
  }
  return found
}

function cssReport(before: string, after: string): string[] {
  const old = tokens(before)
  const now = tokens(after)
  const added = [...now.keys()].filter((key) => !old.has(key))
  const altered = [...now.keys()].filter(
    (key) => old.has(key) && old.get(key) !== now.get(key),
  )
  const lines = [`${STYLES} changed.`]
  if (added.length > 0) {
    lines.push(
      `  New tokens: ${added.join(', ')}. Give them values that fit your design, in :root and .dark.`,
    )
  }
  if (altered.length > 0) {
    lines.push(
      `  shadcn changed your values for ${altered.join(', ')}. Put your values back.`,
    )
  }
  return lines
}

function shortReason(output: string): string {
  if (NETWORK_TROUBLE.test(output)) {
    return 'Could not reach the shadcn registry. Check the network connection and run the command again.'
  }
  const lines = output
    .split('\n')
    .map((line) => line.trimEnd())
    .filter((line) => line !== '' && !NOISE.test(line))
  return lines.slice(-MOST_SHOWN_LINES).join('\n')
}

function requested(words: string[]): string[] {
  return [
    ...new Set(
      words.flatMap((word) =>
        word
          .split(/[\s,]+/)
          .map((name) => name.trim().toLowerCase())
          .filter((name) => name !== ''),
      ),
    ),
  ]
}

function add(names: string[]): number {
  if (names.length === 0) {
    say(
      'Name the shadcn components to add, for example: make component name="select pagination"',
    )
    return 2
  }
  const unknown = names.filter((name) => !SHADCN_COMPONENTS.has(name))
  if (unknown.length > 0) {
    for (const name of unknown) {
      const guess = closest(name)
      say(
        `'${name}' is not a shadcn component.${guess === undefined ? '' : ` Did you mean '${guess}'?`}`,
      )
    }
    say(`The shadcn components are: ${[...SHADCN_COMPONENTS].join(', ')}.`)
    say(
      'If shadcn has nothing that fits, build a pattern in src/components/patterns from these components, or stop and ask the user.',
    )
    return 2
  }
  if (!existsSync(SHADCN)) {
    say('shadcn is not installed. Run `make setup` first.')
    return 1
  }
  const before = snapshot()
  say(`Adding ${names.join(', ')} from shadcn...`)
  const done = spawnSync(SHADCN, ['add', ...names, '--yes', '--overwrite'], {
    cwd: frontend,
    encoding: 'utf8',
    env: { ...process.env, CI: '1' },
  })
  const output = `${done.stdout ?? ''}\n${done.stderr ?? ''}`
  const failed = done.error !== undefined || done.status !== 0
  const kept: string[] = []
  for (const [path, body] of before) {
    const allowed =
      !failed && (path === STYLES || KEPT_OUTSIDE_SOURCE.includes(path))
    if (changed(path, body) && !allowed) {
      restore(path, body)
      if (path !== 'components.json') {
        kept.push(path)
      }
    }
  }
  const added = filesUnder(SOURCE).filter((path) => !before.has(path))
  if (failed) {
    for (const path of added) {
      rmSync(join(frontend, path))
    }
    say('shadcn could not add the components, so nothing was changed.')
    say(shortReason(done.error?.message ?? output))
    return 1
  }
  report(names, added, kept, before, output)
  return 0
}

function list(paths: string[]): void {
  for (const path of paths) {
    say(`  ${path}`)
  }
}

function readText(path: string): string | undefined {
  const full = join(frontend, path)
  return existsSync(full) ? readFileSync(full, 'utf8') : undefined
}

function report(
  names: string[],
  added: string[],
  kept: string[],
  before: Map<string, Buffer>,
  output: string,
): void {
  if (added.length > 0) {
    say('Added:')
    list(added)
  } else {
    say(`Nothing new: the project already has ${names.join(', ')}.`)
  }
  if (kept.length > 0) {
    say(
      'Kept your version (shadcn tried to replace it with the stock one). To take the stock one, delete the file and run the command again:',
    )
    list(kept)
  }
  const oldPackages = packages(before.get('package.json')?.toString('utf8'))
  const newPackages = [...packages(readText('package.json'))].filter(
    (name) => !oldPackages.has(name),
  )
  if (newPackages.length > 0) {
    say(
      `package.json changed. New packages: ${newPackages.join(', ')}. The pull request lists them for review.`,
    )
  }
  const oldCss = before.get(STYLES)?.toString('utf8') ?? ''
  const newCss = readText(STYLES) ?? ''
  if (oldCss !== newCss) {
    cssReport(oldCss, newCss).forEach((line) => say(line))
  }
  for (const [note] of output.matchAll(SHADCN_NOTE)) {
    say(`shadcn says: ${note}`)
  }
  const inUi = added.filter(
    (path) => path.startsWith('src/components/ui/') && path.endsWith('.tsx'),
  )
  const outside = added.filter((path) => !path.startsWith('src/components/ui/'))
  say()
  say('Next:')
  say(
    '  1. Style each new component to match the design system. Compare it with its neighbours, such as select with input, and change it in src/components/ui, not in a screen.',
  )
  say(
    `  2. Show ${inUi.length > 0 ? inUi.map((path) => relative('src/components/ui', path).replace(/\.tsx$/, '')).join(', ') : 'each new component'} in src/components/design-guide.tsx in every variant, size and state. \`make check name=frontend-design\` fails until you do.`,
  )
  say(
    '  3. Look at /design in light and dark at 1280 and 390 px, then build the screen from the components.',
  )
  if (outside.length > 0) {
    say(
      `  4. shadcn also wrote ${outside.join(', ')}. The usual checks apply to it.`,
    )
  }
}

try {
  process.exitCode = add(requested(process.argv.slice(2)))
} catch (problem) {
  say(
    `make component stopped: ${problem instanceof Error ? problem.message : String(problem)}`,
  )
  process.exitCode = 1
}
