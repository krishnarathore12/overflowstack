import { existsSync, readdirSync, readFileSync, realpathSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

import { motionProblems } from './motion-rules.ts'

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
const ICONS = 'src/components/icons.tsx'
const HOOKS = 'hooks'
const PALETTE_OFF =
  '@theme { --color-*: initial; --color-black: #000; --color-white: #fff; }'
const TAILWIND_PALETTE =
  /--color-(slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d+\s*:/
const TEST_FILE = /\.test\.tsx?$/
const STOCK_EXPORTS: Record<string, string[]> = {
  'scroll-area': ['ScrollBar'],
  sonner: ['Toaster'],
}
const ALLOWED_EXPORT = /^use[A-Z]|Variants$/

const frontend = fileURLToPath(new URL('.', import.meta.url))

type Problem = {
  rule: string
  path: string
  text: string
  line?: number
  guide?: boolean
}

function problem(rule: string, path: string, text: string): Problem {
  return { rule, path, text }
}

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

function exportedNames(source: string): string[] {
  const code = source
    .replaceAll(/\/\*[\s\S]*?\*\//g, '')
    .replaceAll(/^\s*\/\/.*$/gm, '')
  const names: string[] = []
  const declared =
    /^export\s+(?:default\s+)?(?:async\s+)?(?:function\*?|const|let|var|class)\s+([\w$]+)/gm
  for (const [, name] of code.matchAll(declared)) {
    names.push(name ?? '')
  }
  for (const [, list] of code.matchAll(/^export\s*\{([^}]*)\}/gm)) {
    for (const item of (list ?? '').split(',')) {
      const name = item.trim()
      if (name !== '' && !name.startsWith('type ')) {
        names.push(name.split(/\s+as\s+/).at(-1) ?? name)
      }
    }
  }
  for (const [, rest] of code.matchAll(/^export\s+default\s+(.*)$/gm)) {
    if (!/^(async\s+)?(function|class)\b/.test(rest ?? '')) {
      names.push(
        /^[\w$]+\s*;?\s*$/.test(rest ?? '')
          ? (rest ?? '').replace(/\W/g, '')
          : 'default',
      )
    }
  }
  if (/^export\s*\*/m.test(code)) {
    names.push('*')
  }
  return names
}

function exportProblems(path: string, name: string): Problem[] {
  const prefix = name.replaceAll('-', '').toLowerCase()
  const stock = STOCK_EXPORTS[name] ?? []
  const stray = exportedNames(read(path)).filter(
    (exported) =>
      !exported.toLowerCase().startsWith(prefix) &&
      !ALLOWED_EXPORT.test(exported) &&
      !stock.includes(exported),
  )
  if (stray.length === 0) {
    return []
  }
  return [
    problem(
      'stray-export',
      path,
      `exports ${stray.join(', ')} besides the parts of ${name}. A file in ${UI} exports only the parts of its shadcn component, named after the file, such as Card and CardHeader in card.tsx. Make a new piece from these components as a pattern in ${PATTERNS}, or as a variant of the component.`,
    ),
  ]
}

function uiProblems(): Problem[] {
  const problems: Problem[] = []
  for (const entry of entries(UI)) {
    const path = `${UI}/${entry.name}`
    if (entry.folder) {
      if (entry.name !== HOOKS) {
        problems.push(
          problem(
            'not-a-shadcn-component',
            path,
            `only shadcn components and their hooks folder belong in ${UI}. Move this folder out, or make it a pattern in ${PATTERNS}.`,
          ),
        )
        continue
      }
      for (const hook of entries(path)) {
        if (hook.folder || !/^use-[\w-]+\.ts$/.test(hook.name)) {
          problems.push(
            problem(
              'not-a-shadcn-component',
              `${path}/${hook.name}`,
              `${UI}/${HOOKS} holds only the hooks shadcn adds, one use-<name>.ts file each. Move this somewhere else, such as src/lib, or make it a pattern in ${PATTERNS}.`,
            ),
          )
        }
      }
      continue
    }
    const name = entry.name.replace(/\.tsx$/, '')
    if (!entry.name.endsWith('.tsx') || !SHADCN_COMPONENTS.has(name)) {
      problems.push(
        problem(
          'not-a-shadcn-component',
          path,
          `not a shadcn component. ${UI} holds only stock shadcn components, tuned to your design. Build this from shadcn components as a pattern in ${PATTERNS}, or add the shadcn one with \`make component name=<component>\`.`,
        ),
      )
      continue
    }
    problems.push(...exportProblems(path, name))
  }
  return problems
}

function patternProblems(): Problem[] {
  return entries(PATTERNS)
    .filter(
      (entry) =>
        !TEST_FILE.test(entry.name) &&
        (entry.folder || !entry.name.endsWith('.tsx')),
    )
    .map((entry) =>
      problem(
        'not-a-pattern',
        `${PATTERNS}/${entry.name}`,
        `${PATTERNS} holds only pattern components, one .tsx file each. Move this file somewhere else.`,
      ),
    )
}

function guideProblems(): Problem[] {
  const guide = read(GUIDE)
  if (guide === '') {
    return [
      problem(
        'no-design-guide',
        GUIDE,
        `the design guide is missing. Create it with a DesignGuide component that shows every component in ${UI} and every pattern in ${PATTERNS}, and show it at /design from ${ROUTE}. The design-system skill has the steps.`,
      ),
    ]
  }
  const problems: Problem[] = []
  if (!read(ROUTE).includes('@/components/design-guide')) {
    problems.push(
      problem(
        'no-design-guide',
        ROUTE,
        `the /design page must show the design guide. Import DesignGuide from '@/components/design-guide' there.`,
      ),
    )
  }
  const folders = [
    { folder: UI, shown: importedFrom(guide, 'ui'), from: '@/components/ui' },
    {
      folder: PATTERNS,
      shown: importedFrom(guide, 'patterns'),
      from: '@/components/patterns',
    },
  ]
  for (const { folder, shown, from } of folders) {
    for (const entry of entries(folder)) {
      const name = entry.name.replace(/\.tsx$/, '')
      if (
        entry.folder ||
        !entry.name.endsWith('.tsx') ||
        TEST_FILE.test(entry.name) ||
        (folder === UI && !SHADCN_COMPONENTS.has(name)) ||
        shown.has(name)
      ) {
        continue
      }
      problems.push({
        rule: 'not-in-the-guide',
        path: `${folder}/${entry.name}`,
        text: `not shown in the design guide. Import it in ${GUIDE} from '${from}/${name}' and show it in each of its variants, sizes and states.`,
        guide: true,
      })
    }
  }
  return problems
}

function namesFrom(source: string, path: string): string[] {
  const statement = new RegExp(
    String.raw`^import\s+\{([^}]*)\}\s+from\s*['"]${path}['"]`,
    'gm',
  )
  return [...source.matchAll(statement)].flatMap(([, list]) =>
    (list ?? '')
      .split(',')
      .map((name) => name.trim())
      .filter((name) => /^[A-Z]/.test(name)),
  )
}

function inCardProblems(): Problem[] {
  const guide = read(GUIDE)
  if (!/<InCard[\s>]/.test(guide)) {
    return []
  }
  const placed = [...guide.matchAll(/<(InCard|PageWide)[\s>][\s\S]*?<\/\1>/g)]
    .map(([block]) => block)
    .join('\n')
  return entries(PATTERNS)
    .map(({ name }) => name.replace(/\.tsx$/, ''))
    .filter((name) => {
      const parts = namesFrom(guide, `@/components/patterns/${name}`)
      return (
        parts.length > 0 &&
        !parts.some((part) => new RegExp(String.raw`<${part}\b`).test(placed))
      )
    })
    .map((name) => ({
      rule: 'not-shown-in-a-card',
      path: `${PATTERNS}/${name}.tsx`,
      text: `the design guide does not show it inside a card, where it can look wrong. In ${GUIDE}, show it a second time in <InCard>, or in <PageWide> if it is as wide as the page.`,
      guide: true,
    }))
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

function preludes(css: string): string[] {
  return [...css.matchAll(/([^;{}]*)\{/g)].map(([, prelude]) =>
    (prelude ?? '').replaceAll(/(["'])[^"']*\1/g, '').trim(),
  )
}

function selectorProblems(css: string): Problem[] {
  const problems: Problem[] = []
  for (const prelude of preludes(css)) {
    const shown = prelude.replaceAll(/\s+/g, ' ')
    const own =
      /^@utility\b/.test(prelude) ||
      /^@layer\b[^{]*\b(components|utilities)\b/.test(prelude)
    const classes = prelude.startsWith('@')
      ? []
      : [...prelude.matchAll(/\.(-?[A-Za-z_][\w-]*)/g)]
          .map(([, name]) => name ?? '')
          .filter((name) => name !== 'dark')
    if (own || classes.length > 0) {
      problems.push(
        problem(
          'own-class',
          STYLES,
          `\`${shown}\` makes a class of its own. ${STYLES} holds tokens, and element styles in @layer base; the only class it styles is .dark. Put the look in a component or a variant in ${UI}, or a pattern in ${PATTERNS}.`,
        ),
      )
    }
  }
  return problems
}

function colourProblems(): Problem[] {
  const css = withoutComments(read(STYLES))
  if (css === '') {
    return [
      problem('colour-missing', STYLES, 'missing. It holds the design tokens.'),
    ]
  }
  const light = blocks(css, /(^|[\s,}]):root\s*\{/g)
  const dark = blocks(css, /(^|[\s,}])\.dark\s*\{/g)
  const problems: Problem[] = []
  for (const name of MAIN_COLOURS) {
    const missing = [
      ...(declares(light, name) ? [] : ['light (:root)']),
      ...(declares(dark, name) ? [] : ['dark (.dark)']),
    ]
    if (missing.length > 0) {
      problems.push(
        problem(
          'colour-missing',
          STYLES,
          `--${name} has no ${missing.join(' and no ')} value. Give every main colour a value in both :root and .dark.`,
        ),
      )
    }
  }
  const theme = blocks(css, /@theme\b[^{]*\{/g)
  if (!/--color-\*\s*:\s*initial\b/.test(theme)) {
    problems.push(
      problem(
        'tailwind-colours',
        STYLES,
        `Tailwind's own colours are switched on, so screens could use bg-pink-500. Add \`${PALETTE_OFF}\` after the imports.`,
      ),
    )
  }
  const brought = TAILWIND_PALETTE.exec(theme)
  if (brought !== null) {
    problems.push(
      problem(
        'tailwind-colours',
        STYLES,
        `${brought[0].replace(/\s*:$/, '')} brings back one of Tailwind's own colours. Name the colour for its role instead, such as --color-success, and set it in :root and .dark.`,
      ),
    )
  }
  return [...problems, ...selectorProblems(css)]
}

function stylesheets(folder: string): string[] {
  return entries(folder).flatMap((entry) => {
    const path = `${folder}/${entry.name}`
    if (entry.folder) {
      return stylesheets(path)
    }
    return entry.name.endsWith('.css') && path !== STYLES ? [path] : []
  })
}

function stylesheetProblems(): Problem[] {
  return stylesheets('src').flatMap((path) => {
    const css = read(path).replaceAll(/\/\*[\s\S]*?\*\//g, (comment) =>
      comment.replaceAll(/[^\n]/g, ' '),
    )
    const styled = [...css.matchAll(/([^;{}]+)\{/g)]
      .map(({ 1: prelude = '', index }) => ({
        shown: prelude.trim().replaceAll(/\s+/g, ' '),
        line: css.slice(0, index + prelude.search(/\S|$/)).split('\n').length,
      }))
      .filter(({ shown }) => !shown.startsWith('@'))
    const found = styled.length > 0 ? styled : [{ shown: 'this file', line: 1 }]
    return found.map(({ shown, line }) => ({
      rule: 'own-stylesheet',
      path,
      line,
      text: `${shown} is styled outside the design system. ${STYLES} is the only stylesheet. Put the look in a component or a variant in ${UI}, or a pattern in ${PATTERNS}, and the layout in the screen's own classes.`,
    }))
  })
}

function packagesIn(source: string): string[] {
  return [...source.matchAll(/^(?:import|export)\b[^'"]*?['"]([^'"]+)['"]/gm)]
    .map(([, name]) => name ?? '')
    .filter((name) => !/^(?:\.|@\/|react$)/.test(name))
}

function sources(folder: string): string[] {
  return entries(folder).flatMap((entry) => {
    const path = `${folder}/${entry.name}`
    if (entry.folder) {
      return path === UI ? [] : sources(path)
    }
    return /\.tsx?$/.test(entry.name) && path !== ICONS ? [path] : []
  })
}

function iconProblems(): Problem[] {
  const sets = packagesIn(read(ICONS))
  if (sets.length === 0) {
    return []
  }
  return sources('src').flatMap((path) =>
    packagesIn(read(path))
      .filter((name) => sets.includes(name))
      .map((name) =>
        problem(
          'icon-from-elsewhere',
          path,
          `takes an icon straight from ${name}. Icons come from '@/components/icons'. Export the icon there, in ${ICONS}, and import it from there, so that the icon set can change in one file.`,
        ),
      ),
  )
}

function designSystemProblems(): Problem[] {
  return [
    ...iconProblems(),
    ...uiProblems(),
    ...patternProblems(),
    ...guideProblems(),
    ...inCardProblems(),
    ...colourProblems(),
    ...stylesheetProblems(),
    ...motionProblems(),
  ]
}

if (import.meta.main) {
  const given = process.argv.slice(2)
  const edited = given
    .filter((word) => word !== '--json')
    .map((path) => resolve(path))
    .map((path) =>
      relative(frontend, existsSync(path) ? realpathSync(path) : path),
    )
  const problems = designSystemProblems().filter(
    ({ path, guide }) =>
      edited.length === 0 || (edited.includes(path) && guide !== true),
  )
  if (given.includes('--json')) {
    process.stdout.write(
      JSON.stringify(
        problems.map(({ rule, path, text, line = 0 }) => ({
          rule,
          path,
          line,
          message: text,
        })),
      ),
    )
  } else {
    process.stdout.write(
      problems
        .map(
          ({ path, text, line }) =>
            `${path}${line === undefined ? '' : `:${line}`}: ${text}\n`,
        )
        .join(''),
    )
  }
  process.exitCode = problems.length === 0 ? 0 : 1
}
