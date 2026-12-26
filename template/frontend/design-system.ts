import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

export const SHADCN_COMPONENTS: ReadonlySet<string> = new Set([
  'accordion',
  'alert',
  'alert-dialog',
  'aspect-ratio',
  'attachment',
  'avatar',
  'badge',
  'breadcrumb',
  'bubble',
  'button',
  'button-group',
  'calendar',
  'card',
  'carousel',
  'chart',
  'checkbox',
  'code-block',
  'collapsible',
  'combobox',
  'command',
  'context-menu',
  'dialog',
  'direction',
  'drawer',
  'dropdown-menu',
  'empty',
  'field',
  'form',
  'hover-card',
  'input',
  'input-group',
  'input-otp',
  'item',
  'kbd',
  'label',
  'marker',
  'menubar',
  'message',
  'message-scroller',
  'native-select',
  'navigation-menu',
  'pagination',
  'popover',
  'progress',
  'questionnaire',
  'radio-group',
  'resizable',
  'scroll-area',
  'select',
  'separator',
  'sheet',
  'sidebar',
  'skeleton',
  'slider',
  'sonner',
  'spinner',
  'switch',
  'table',
  'tabs',
  'textarea',
  'toggle',
  'toggle-group',
  'tooltip',
  'trace',
])

const MAIN_COLOURS = [
  'background',
  'foreground',
  'primary',
  'primary-foreground',
  'muted',
  'muted-foreground',
  'border',
  'input',
  'ring',
  'destructive',
  'card',
  'popover',
]

const UI = 'src/components/ui'
const PATTERNS = 'src/components/patterns'
const GUIDE = 'src/components/design-guide.tsx'
const ROUTE = 'src/routes/design.tsx'
const STYLES = 'src/index.css'
const HOOKS = 'hooks'
const PALETTE_OFF =
  '@theme { --color-*: initial; --color-black: #000; --color-white: #fff; }'
const TAILWIND_PALETTE =
  /--color-(slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d+\s*:/
const TEST_FILE = /\.test\.tsx?$/

const frontend = fileURLToPath(new URL('.', import.meta.url))

function read(path: string): string {
  const full = join(frontend, path)
  return existsSync(full) ? readFileSync(full, 'utf8') : ''
}

function entries(folder: string): { name: string; folder: boolean }[] {
  const full = join(frontend, folder)
  if (!existsSync(full)) {
    return []
  }
  return readdirSync(full, { withFileTypes: true })
    .filter((entry) => entry.name !== '.DS_Store')
    .map((entry) => ({ name: entry.name, folder: entry.isDirectory() }))
    .toSorted((a, b) => a.name.localeCompare(b.name))
}

function onlyTypes(clause: string): boolean {
  if (/^type\s/.test(clause)) {
    return true
  }
  const named = /^\{([^}]*)\}$/.exec(clause)?.[1]
  if (named === undefined) {
    return false
  }
  const names = named
    .split(',')
    .map((name) => name.trim())
    .filter((name) => name !== '')
  return names.length > 0 && names.every((name) => /^type\s/.test(name))
}

function importedFrom(source: string, folder: string): Set<string> {
  const found = new Set<string>()
  const statement = new RegExp(
    String.raw`^\s*import\s+([^'"]+?)\s+from\s*['"]@/components/${folder}/([\w-]+)['"]`,
    'gm',
  )
  for (const match of source.matchAll(statement)) {
    const [, clause, name] = match
    if (
      clause !== undefined &&
      name !== undefined &&
      !onlyTypes(clause.trim())
    ) {
      found.add(name)
    }
  }
  return found
}

function withoutComments(css: string): string {
  return css.replaceAll(/\/\*[\s\S]*?\*\//g, '')
}

function blocks(css: string, selector: RegExp): string {
  const found: string[] = []
  for (const match of css.matchAll(selector)) {
    const start = (match.index ?? 0) + match[0].length
    const end = css.indexOf('}', start)
    found.push(css.slice(start, end === -1 ? undefined : end))
  }
  return found.join('\n')
}

function declares(block: string, name: string): boolean {
  return new RegExp(String.raw`(^|[\s;{])--${name}\s*:\s*[^\s;]`).test(block)
}

function uiProblems(): string[] {
  const problems: string[] = []
  for (const entry of entries(UI)) {
    const path = `${UI}/${entry.name}`
    if (entry.folder) {
      if (entry.name !== HOOKS) {
        problems.push(
          `${path}: only shadcn components and their hooks folder belong in ${UI}. Move this folder out, or make it a pattern in ${PATTERNS}.`,
        )
      }
      continue
    }
    const name = entry.name.replace(/\.tsx$/, '')
    if (!entry.name.endsWith('.tsx') || !SHADCN_COMPONENTS.has(name)) {
      problems.push(
        `${path}: not a shadcn component. ${UI} holds only stock shadcn components, tuned to your design. Build this from shadcn components as a pattern in ${PATTERNS}, or add the shadcn one with \`make component name=<component>\`.`,
      )
    }
  }
  return problems
}

function patternProblems(): string[] {
  const problems: string[] = []
  for (const entry of entries(PATTERNS)) {
    const path = `${PATTERNS}/${entry.name}`
    if (TEST_FILE.test(entry.name)) {
      continue
    }
    if (entry.folder || !entry.name.endsWith('.tsx')) {
      problems.push(
        `${path}: ${PATTERNS} holds only pattern components, one .tsx file each. Move this file somewhere else.`,
      )
      continue
    }
    if (importedFrom(read(path), 'ui').size === 0) {
      problems.push(
        `${path}: a pattern is made from shadcn components, and this one imports none. Import what it needs from @/components/ui.`,
      )
    }
  }
  return problems
}

function guideProblems(): string[] {
  const guide = read(GUIDE)
  if (guide === '') {
    return [
      `${GUIDE}: the design guide is missing. Create it with a DesignGuide component that shows every component in ${UI} and every pattern in ${PATTERNS}, and show it at /design from ${ROUTE}. The design-system skill has the steps.`,
    ]
  }
  const problems: string[] = []
  if (!read(ROUTE).includes('@/components/design-guide')) {
    problems.push(
      `${ROUTE}: the /design page must show the design guide. Import DesignGuide from '@/components/design-guide' there.`,
    )
  }
  const shown = {
    ui: importedFrom(guide, 'ui'),
    patterns: importedFrom(guide, 'patterns'),
  }
  const folders = [
    { folder: UI, shown: shown.ui, from: '@/components/ui' },
    { folder: PATTERNS, shown: shown.patterns, from: '@/components/patterns' },
  ]
  for (const { folder, shown: names, from } of folders) {
    for (const entry of entries(folder)) {
      const name = entry.name.replace(/\.tsx$/, '')
      if (
        entry.folder ||
        !entry.name.endsWith('.tsx') ||
        TEST_FILE.test(entry.name) ||
        (folder === UI && !SHADCN_COMPONENTS.has(name))
      ) {
        continue
      }
      if (!names.has(name)) {
        problems.push(
          `${folder}/${entry.name}: not shown in the design guide. Import it in ${GUIDE} from '${from}/${name}' and show it in each of its variants, sizes and states.`,
        )
      }
    }
  }
  return problems
}

function colourProblems(): string[] {
  const css = withoutComments(read(STYLES))
  if (css === '') {
    return [`${STYLES}: missing. It holds the design tokens.`]
  }
  const light = blocks(css, /(^|[\s,}]):root\s*\{/g)
  const dark = blocks(css, /(^|[\s,}])\.dark\s*\{/g)
  const problems: string[] = []
  for (const name of MAIN_COLOURS) {
    const missing = [
      ...(declares(light, name) ? [] : ['light (:root)']),
      ...(declares(dark, name) ? [] : ['dark (.dark)']),
    ]
    if (missing.length > 0) {
      problems.push(
        `${STYLES}: --${name} has no ${missing.join(' and no ')} value. Give every main colour a value in both :root and .dark.`,
      )
    }
  }
  const theme = blocks(css, /@theme\b[^{]*\{/g)
  if (!/--color-\*\s*:\s*initial\b/.test(theme)) {
    problems.push(
      `${STYLES}: Tailwind's own colours are switched on, so screens could use bg-pink-500. Add \`${PALETTE_OFF}\` after the imports.`,
    )
  }
  const brought = TAILWIND_PALETTE.exec(theme)
  if (brought !== null) {
    problems.push(
      `${STYLES}: ${brought[0].replace(/\s*:$/, '')} brings back one of Tailwind's own colours. Name the colour for its role instead, such as --color-success, and set it in :root and .dark.`,
    )
  }
  return problems
}

function designSystemProblems(): string[] {
  return [
    ...uiProblems(),
    ...patternProblems(),
    ...guideProblems(),
    ...colourProblems(),
  ]
}

if (import.meta.main) {
  const problems = designSystemProblems()
  if (problems.length > 0) {
    process.stdout.write(`${problems.join('\n')}\n`)
    process.exitCode = 1
  }
}
