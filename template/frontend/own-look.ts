import { spawnSync } from 'node:child_process'
import { readdirSync, readFileSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

import { z } from 'zod'

const frontend = fileURLToPath(new URL('.', import.meta.url))
const AST_GREP = join(frontend, 'node_modules/@ast-grep/cli/ast-grep')
const RULE = 'no-own-look'
const DESIGN_TOKENS = 'index.css'
const LONGEST_ANSWER = 64 * 1024 * 1024
const MESSAGE =
  'sets a look (colour, type, border, radius, shadow or motion) in a screen, or is not a layout class. A screen only arranges things with flex, grid, gap, padding and width. Take the look from the design system: Hint for small muted text, PageHeader for a title with a description, a part of Card or Table, or a variant of a component. If nothing fits, use the design-system skill to add it to src/index.css, src/components/ui or src/components/patterns.'

const words = (text: string): Set<string> => new Set(text.trim().split(/\s+/))

const LAYOUT_WORDS = words(`
  block inline inline-block flow-root contents hidden list-item
  flex inline-flex grid inline-grid container
  table inline-table table-caption table-cell table-column table-row
  static relative absolute fixed sticky isolate
  visible invisible collapse sr-only not-sr-only
  grow shrink truncate resize transform
  group peer @container
  caption-top caption-bottom
  text-left text-center text-right text-justify text-start text-end
  text-wrap text-nowrap text-balance text-pretty text-ellipsis text-clip
  border-collapse border-separate
  tabular-nums proportional-nums lining-nums oldstyle-nums slashed-zero
  ordinal normal-nums diagonal-fractions stacked-fractions
`)

const LAYOUT_FAMILIES = words(`
  flex grid grow shrink basis order col row auto-cols auto-rows
  gap space-x space-y
  p px py ps pe pt pr pb pl pbs pbe m mx my ms me mt mr mb ml mbs mbe
  w h size min-w max-w min-h max-h aspect columns
  block min-block max-block inline min-inline max-inline
  items justify content self place
  inset start end top right bottom left z float clear isolation
  overflow overscroll object box break table border-spacing
  whitespace wrap hyphens line-clamp align indent list
  scroll snap touch select cursor pointer-events resize appearance
  translate rotate scale skew origin perspective transform backface
  will-change field-sizing contain scrollbar-gutter group peer @container
`)

const LOOK_FAMILIES = words(`
  bg fill stroke text font leading tracking decoration underline-offset
  border divide outline ring shadow inset-shadow inset-ring drop-shadow
  rounded opacity blur backdrop brightness contrast hue-rotate saturate
  mix-blend bg-blend accent caret placeholder
  animate transition duration ease delay
`)

const LOOK_WORDS = words(`
  line-through no-underline not-italic normal-case subpixel-antialiased
`)

const foundSchema = z.array(
  z.object({
    ruleId: z.enum(['class', 'prop']),
    file: z.string(),
    text: z.string(),
    range: z.object({ start: z.object({ line: z.number() }) }),
  }),
)

function utilityOf(name: string): string {
  let depth = 0
  let start = 0
  for (const [index, letter] of name.split('').entries()) {
    depth += Number('[('.includes(letter)) - Number('])'.includes(letter))
    start = letter === ':' && depth === 0 ? index + 1 : start
  }
  return name.slice(start).replace(/^!?-?/, '').replace(/!$/, '')
}

function familyOf(utility: string): string {
  const parts = utility.split(/[-/]/)
  return (
    parts
      .map((_, index) => parts.slice(0, parts.length - 1 - index).join('-'))
      .find((name) => LAYOUT_FAMILIES.has(name) || LOOK_FAMILIES.has(name)) ??
    ''
  )
}

function isLayout(name: string): boolean {
  const utility = utilityOf(name)
  return LAYOUT_WORDS.has(utility) || LAYOUT_FAMILIES.has(familyOf(utility))
}

function isLook(name: string): boolean {
  const utility = utilityOf(name)
  return (
    !isLayout(name) &&
    (LOOK_WORDS.has(utility) ||
      LOOK_FAMILIES.has(familyOf(utility)) ||
      /^\[(?:--|[a-z-]+:)/.test(utility))
  )
}

function reportedAsStylesheets(): Set<string> {
  const source = join(frontend, 'src')
  const rules = readdirSync(source, { recursive: true, encoding: 'utf8' })
    .filter((path) => path.endsWith('.css') && path !== DESIGN_TOKENS)
    .map((path) => readFileSync(join(source, path), 'utf8'))
    .map((css) => css.replaceAll(/\/\*[\s\S]*?\*\/|(["'])[^"']*\1/g, ''))
    .flatMap((css) => Array.from(css.matchAll(/([^;{}]*)\{/g)))
  return new Set(
    rules.flatMap(([, selector = '']) =>
      [...selector.matchAll(/\.(-?[a-z_][\w-]*)/gi)]
        .map(([, name = '']) => name)
        .filter((name) => !isLook(name) && !LOOK_FAMILIES.has(name)),
    ),
  )
}

function textInScreens(paths: string[]) {
  const options = ['scan', '--config', 'sgconfig.looks.yml', '--json=compact']
  const done = spawnSync(AST_GREP, [...options, ...paths], {
    cwd: frontend,
    encoding: 'utf8',
    maxBuffer: LONGEST_ANSWER,
  })
  if (done.error !== undefined || done.stdout.trim() === '') {
    throw new Error(
      `The classes could not be read: ${done.error?.message ?? done.stderr}`,
    )
  }
  return foundSchema.parse(JSON.parse(done.stdout))
}

if (import.meta.main) {
  const given = process.argv.slice(2)
  const paths = given
    .filter((word) => word !== '--json')
    .map((path) => resolve(path))
  const reportedElsewhere = reportedAsStylesheets()
  const problems = textInScreens(paths).flatMap(
    ({ ruleId, file, text, range }) => {
      const wrong = text
        .split(/\s+/)
        .filter((name) => name !== '' && !reportedElsewhere.has(name))
        .filter((name) => (ruleId === 'class' ? !isLayout(name) : isLook(name)))
      return wrong.length === 0
        ? []
        : [
            {
              rule: RULE,
              path: relative(frontend, resolve(frontend, file)),
              line: range.start.line + 1,
              message: `"${wrong.join(' ')}" ${MESSAGE}`,
            },
          ]
    },
  )
  process.stdout.write(
    given.includes('--json')
      ? JSON.stringify(problems)
      : problems
          .map(
            ({ path, line, message }) =>
              `${path}:${line} [${RULE}] ${message}\n`,
          )
          .join(''),
  )
  process.exitCode = problems.length === 0 ? 0 : 1
}
