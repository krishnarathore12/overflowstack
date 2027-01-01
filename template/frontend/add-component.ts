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
const TSC = join(frontend, 'node_modules', '.bin', 'tsc')
const TYPE_ERROR = /^\S.*\(\d+,\d+\): error (TS\d+): (.*)$/
const MISSING_EXPORT =
  /(?:Module|Namespace) '"([^"]+)"' has no exported member|typeof import\("([^"]+)"\)/
const PACKAGE_PATH =
  /["']?\/[^"']*node_modules\/(?:\.pnpm\/[^/]+\/node_modules\/)?((?:@[^/]+\/)?[^/"']+)[^"']*["']?/g
const UNDEFINED_REFUSED = new Set(['TS2375', 'TS2379', 'TS2412'])
const MOST_SHOWN_ERRORS = 6
const LINES_PER_ERROR = 3
const INSTEAD: Record<string, string> = { form: 'field' }
const NETWORK_TROUBLE =
  /ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|EAI_AGAIN|fetch failed|network|Request to \S+ failed/i
const NOISE =
  /^\s+at\s|^\s*(file|node):\/\/|Something went wrong|If the problem persists|try a previous version|npx shadcn@/
const SHADCN_NOTE = /Remember to [^\n]*/g
const MOST_SHOWN_LINES = 15
const OUR_OUTLINE = [
  'focus-visible:outline-2',
  'focus-visible:outline-offset-2',
  'focus-visible:outline-ring',
]
const SOFT_RING =
  /^(?:ring-3|ring-\[3px\]|ring-ring\/50|border-ring|ring-destructive\/\d+|border-destructive\/\d+|outline-1|outline-ring)$/
const NO_OUTLINE = new Set(['outline-none', 'outline-hidden'])
const SPEEDS: Record<string, string> = {
  'duration-100': 'duration-(--motion-menu)',
  'duration-200': 'duration-(--motion-panel)',
}
const OPENS = /^animate-(?:accordion|collapsible)-/
const CHANGES: [RegExp, string[]][] = [
  [
    /^(?:bg|text|border|fill|stroke|decoration)-/,
    ['color', 'background-color', 'border-color'],
  ],
  [/^(?:shadow|ring|inset-ring|inset-shadow)(?:-|$)/, ['box-shadow']],
  [/^opacity-/, ['opacity']],
  [/^-?translate-/, ['translate']],
  [/^-?scale-/, ['scale']],
  [/^-?rotate-/, ['rotate']],
]
const COLOURS = new Set(['color', 'background-color', 'border-color'])
const MOVES_INLINE = /(?:^|[{,\s])(transform|translate|scale|width|height)\s*:/g
const TOOLTIP_WAIT = /\bdelayDuration = 0\b/
const TABLE_CELL = /"p-2 align-middle/
const ROW_SPACE = /--row-space\s*:/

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
  return report(names, added, kept, before, output, fit(added))
}

function variantsOf(name: string): { variants: string[]; utility: string } {
  const variants: string[] = []
  let depth = 0
  let start = 0
  for (const [index, letter] of name.split('').entries()) {
    depth += Number('[('.includes(letter)) - Number('])'.includes(letter))
    if (letter === ':' && depth === 0) {
      variants.push(name.slice(start, index))
      start = index + 1
    }
  }
  return { variants, utility: name.slice(start) }
}

function movesInline(source: string, at: number): string[] {
  const tag = source.slice(source.lastIndexOf('<', at)).split(/(?<!=)>/, 1)[0]
  const style = /\bstyle=\{\{([\s\S]*?)\}\}/.exec(tag ?? '')?.[1] ?? ''
  return [...style.matchAll(MOVES_INLINE)].map(([, property]) =>
    String(property),
  )
}

function namedTransition(classes: string[], moves: string[]): string {
  const named = new Set(moves)
  for (const name of classes) {
    const { variants, utility } = variantsOf(name)
    if (variants.length === 0 || variants.includes('focus-visible')) {
      continue
    }
    for (const [family, properties] of CHANGES) {
      if (family.test(utility)) {
        properties.forEach((property) => named.add(property))
      }
    }
  }
  if ([...named].every((one) => COLOURS.has(one))) {
    return 'transition-colors'
  }
  return named.size === 1 && named.has('opacity')
    ? 'transition-opacity'
    : `transition-[${[...named].join(',')}]`
}

function fitClasses(
  text: string,
  moves: string[],
  noted: (change: string) => void,
): string {
  const classes = text.split(' ')
  const focus = classes.filter((name) =>
    variantsOf(name).variants.some((variant) => variant.startsWith('focus')),
  )
  const softRing = focus.some((name) => {
    const { variants, utility } = variantsOf(name)
    return variants.includes('focus-visible') && SOFT_RING.test(utility)
  })
  const hidden = classes.some((name) => NO_OUTLINE.has(name))
  let fitted = classes
  if (softRing || (hidden && focus.length === 0)) {
    fitted = fitted.filter((name) => {
      const { variants, utility } = variantsOf(name)
      return (
        !NO_OUTLINE.has(name) &&
        !(variants.includes('focus-visible') && SOFT_RING.test(utility))
      )
    })
    fitted.push(...OUR_OUTLINE.filter((name) => !fitted.includes(name)))
    noted(
      softRing
        ? 'the soft focus ring -> a solid outline'
        : `${classes.find((name) => NO_OUTLINE.has(name)) ?? ''} -> a solid outline`,
    )
  }
  fitted = fitted.map((name) => {
    const { variants, utility } = variantsOf(name)
    const prefix = variants.map((variant) => `${variant}:`).join('')
    if (utility === 'transition-all') {
      const named = namedTransition(fitted, moves)
      noted(`transition-all -> ${named}`)
      return `${prefix}${named}`
    }
    const speed = SPEEDS[utility]
    if (speed !== undefined) {
      noted(`${utility} -> ${speed}`)
      return `${prefix}${speed}`
    }
    return name
  })
  const opens = fitted.some((name) => OPENS.test(variantsOf(name).utility))
  const timed = fitted.some((name) =>
    variantsOf(name).utility.startsWith('duration-'),
  )
  const slides = moves.length > 0 && classes.includes('transition-all')
  if ((opens || slides) && !timed) {
    fitted.push('duration-(--motion-panel)', 'ease-(--ease-move)')
    noted(`${opens ? 'opening' : 'moving'} -> duration-(--motion-panel)`)
  }
  return fitted.join(' ')
}

function fit(paths: string[]): Map<string, string[]> {
  const fitted = new Map<string, string[]>()
  for (const path of paths.filter((one) => one.endsWith('.tsx'))) {
    const full = join(frontend, path)
    const before = readFileSync(full, 'utf8')
    const changes = new Map<string, number>()
    const noted = (change: string) => {
      changes.set(change, (changes.get(change) ?? 0) + 1)
    }
    let after = before.replaceAll(
      /"([^"\n]*)"/g,
      (whole, text: string, at: number) =>
        /\s/.test(text) ||
        /^(?:transition-all|duration-\d+|outline-none)$/.test(text)
          ? `"${fitClasses(text, movesInline(before, at), noted)}"`
          : whole,
    )
    if (TOOLTIP_WAIT.test(after)) {
      after = after.replace(TOOLTIP_WAIT, 'delayDuration = 500')
      noted('a tooltip waits 500 ms before the first one opens')
    }
    if (TABLE_CELL.test(after) && ROW_SPACE.test(readText(STYLES) ?? '')) {
      after = after.replace(TABLE_CELL, '"px-2 py-(--row-space) align-middle')
      noted('table cells follow the chosen row height')
    }
    if (after !== before) {
      writeFileSync(full, after)
      fitted.set(
        path,
        [...changes].map(([change, times]) =>
          times === 1 ? change : `${change} (${times})`,
        ),
      )
    }
  }
  return fitted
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

type TypeError = { code: string; message: string; lines: string[] }

function typeErrors(): TypeError[] {
  const done = spawnSync(TSC, ['-b', '--pretty', 'false'], {
    cwd: frontend,
    encoding: 'utf8',
  })
  const output = `${done.stdout ?? ''}\n${done.stderr ?? ''}`
  const errors: TypeError[] = []
  for (const line of output.split('\n')) {
    const shown = line.replaceAll(PACKAGE_PATH, '"$1"')
    const start = TYPE_ERROR.exec(shown)
    const last = errors.at(-1)
    if (start !== null) {
      errors.push({
        code: start[1] ?? '',
        message: start[2] ?? '',
        lines: [shown],
      })
    } else if (last !== undefined && shown.startsWith(' ')) {
      last.lines.push(shown)
    }
  }
  if (errors.length === 0 && (done.error !== undefined || done.status !== 0)) {
    const reason = shortReason(done.error?.message ?? output)
    return [{ code: '', message: reason, lines: reason.split('\n') }]
  }
  return errors
}

function packageOf(module: string): string {
  const parts = module.split('/')
  return (module.startsWith('@') ? parts.slice(0, 2) : parts.slice(0, 1)).join(
    '/',
  )
}

function installedVersion(name: string): string {
  const manifest = readText(join('node_modules', name, 'package.json'))
  const parsed: unknown =
    manifest === undefined ? undefined : JSON.parse(manifest)
  const version: unknown =
    typeof parsed === 'object' && parsed !== null
      ? Reflect.get(parsed, 'version')
      : undefined
  return typeof version === 'string' ? `${name}@${version}` : name
}

function typesPass(names: string[], oldPackages: Set<string>): boolean {
  const errors = typeErrors()
  if (errors.length === 0) {
    say('Types: the type check passes.')
    return true
  }
  say(
    `Types: the type check FAILS with ${errors.length} error${errors.length === 1 ? '' : 's'}. The new files are kept, but do not use them until the types pass:`,
  )
  for (const error of errors.slice(0, MOST_SHOWN_ERRORS)) {
    const [first, ...more] = error.lines.slice(0, LINES_PER_ERROR)
    say(`  ${first?.trim() ?? ''}`)
    more.forEach((line) => say(`      ${line.trim()}`))
  }
  if (errors.length > MOST_SHOWN_ERRORS) {
    say(
      `  and ${errors.length - MOST_SHOWN_ERRORS} more. \`make check name=frontend-types\` shows them all.`,
    )
  }
  const stale = new Set(
    errors
      .map(({ message }) => {
        const found = MISSING_EXPORT.exec(message)
        return found?.[1] ?? found?.[2]
      })
      .filter((module) => module !== undefined)
      .map(packageOf)
      .filter((name) => oldPackages.has(name)),
  )
  say('What to do:')
  for (const name of stale) {
    say(
      `  ${installedVersion(name)} was already in the project and is older than ${names.join(', ')} needs. Update it with \`pnpm --dir frontend add ${name}@latest\`, then check the screens that use it.`,
    )
  }
  if (errors.some(({ code }) => UNDEFINED_REFUSED.has(code))) {
    say(
      '  The project turns on exactOptionalPropertyTypes, so the new file cannot pass on a prop that may be undefined. Pass it only when it is set, such as {...(theme === undefined ? {} : { theme })}.',
    )
  }
  say(
    `  ${stale.size > 0 ? 'If errors remain, tune' : 'Tune'} the new files in src/components/ui until \`make check name=frontend-types\` passes. Do not loosen tsconfig and do not add @ts- comments.`,
  )
  return false
}

function importedAnywhere(name: string): boolean {
  const quoted = ["'", '"'].flatMap((quote) => [
    `${quote}${name}${quote}`,
    `${quote}${name}/`,
  ])
  return filesUnder(SOURCE).some((path) => {
    const text = readText(path) ?? ''
    return quoted.some((form) => text.includes(form))
  })
}

function report(
  names: string[],
  added: string[],
  kept: string[],
  before: Map<string, Buffer>,
  output: string,
  fitted: Map<string, string[]>,
): number {
  const missing = names.filter(
    (name) => !existsSync(join(frontend, `src/components/ui/${name}.tsx`)),
  )
  const present = names.filter((name) => !missing.includes(name))
  if (added.length > 0) {
    say('Added:')
    list(added)
  } else if (present.length > 0) {
    say(`Nothing new: the project already has ${present.join(', ')}.`)
  }
  const style =
    /"style"\s*:\s*"([^"]+)"/.exec(readText('components.json') ?? '')?.[1] ??
    'chosen'
  for (const name of missing) {
    const other = INSTEAD[name]
    say(
      `shadcn wrote no file for '${name}': it has no ${name} in the ${style} style.${other === undefined ? ' Pick another component, or stop and ask the user.' : ` Use ${other} instead: \`make component name=${other}\`.`}`,
    )
  }
  if (fitted.size > 0) {
    say(
      'Fitted to the design system, in the new files only. Check what is left with `make check name=frontend-design`:',
    )
    for (const [path, changes] of fitted) {
      say(`  ${path}: ${changes.join(', ')}`)
    }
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
  const unused = newPackages.filter((name) => !importedAnywhere(name))
  if (unused.length > 0) {
    say(
      `  No file imports ${unused.join(', ')}, so \`make check name=frontend-unused\` will fail. Remove ${unused.length === 1 ? 'it' : 'them'} with \`pnpm --dir frontend remove ${unused.join(' ')}\` unless you import ${unused.length === 1 ? 'it' : 'them'}.`,
    )
  }
  const oldCss = before.get(STYLES)?.toString('utf8') ?? ''
  const newCss = readText(STYLES) ?? ''
  if (oldCss !== newCss) {
    cssReport(oldCss, newCss).forEach((line) => say(line))
  }
  for (const note of new Set(output.match(SHADCN_NOTE))) {
    say(`shadcn says: ${note}`)
  }
  if (added.length === 0 && newPackages.length === 0) {
    return missing.length === 0 ? 0 : 1
  }
  say()
  const typed = typesPass(names, oldPackages)
  const inUi = added.filter(
    (path) => path.startsWith('src/components/ui/') && path.endsWith('.tsx'),
  )
  const outside = added.filter((path) => !path.startsWith('src/components/ui/'))
  say()
  say('Next:')
  say(
    `  1. ${typed ? 'Style' : 'Make the types pass, as above. Then style'} each new component to match the design system. Compare it with its neighbours, such as select with input, and change it in src/components/ui, not in a screen.`,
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
  return typed && missing.length === 0 ? 0 : 1
}

try {
  process.exitCode = add(requested(process.argv.slice(2)))
} catch (problem) {
  say(
    `make component stopped: ${problem instanceof Error ? problem.message : String(problem)}`,
  )
  process.exitCode = 1
}
