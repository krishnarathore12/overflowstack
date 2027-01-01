import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const frontend = fileURLToPath(new URL('.', import.meta.url))
const STYLES = 'src/index.css'
const PARTS = ['src/components/ui', 'src/components/patterns']
const SCREENS = 'src'
const OWN_MOTION = /--motion-quick\s*:/
const SPEEDS =
  'Use duration-(--motion-quick) for hover and press, duration-(--motion-menu) for menus, tooltips and fades, and duration-(--motion-panel) for dialogs, panels and anything that changes place or size. When less motion is asked for, --motion-panel is 0.'
const WAITING = /\b(isPending|isFetching|isSubmitting)\b/
const DISABLED = /\bdisabled=\{([^}]*)\}/g

export type MotionProblem = {
  rule: string
  path: string
  text: string
  line: number
}

const RULES: {
  rule: string
  wrong: RegExp
  text: (found: string) => string
}[] = [
  {
    rule: 'transition-all',
    wrong: /^transition-(?:all|\[all\])$/,
    text: (found) =>
      `\`${found}\` animates every property, the focus outline too. Name what changes, such as transition-colors, transition-opacity or transition-[color,background-color,translate].`,
  },
  {
    rule: 'ease-in',
    wrong: /^ease-in$/,
    text: (found) =>
      `\`${found}\` starts slowly, so the part seems late. Use ease-(--ease-enter) for what appears or leaves, and ease-(--ease-move) for what changes place or size.`,
  },
  {
    rule: 'time-by-hand',
    wrong: /^duration-(?:[1-9]\d*|\[[^\]]+\])$/,
    text: (found) => `\`${found}\` is a time written by hand. ${SPEEDS}`,
  },
]

function read(path: string): string {
  const full = join(frontend, path)
  return existsSync(full) ? readFileSync(full, 'utf8') : ''
}

function hasOwnMotion(): boolean {
  return OWN_MOTION.test(read(STYLES).replaceAll(/\/\*[\s\S]*?\*\//g, ''))
}

function files(folder: string, keep: (path: string) => boolean): string[] {
  const full = join(frontend, folder)
  if (!existsSync(full)) {
    return []
  }
  return readdirSync(full, { withFileTypes: true })
    .filter((entry) => entry.name !== '.DS_Store')
    .flatMap((entry) => {
      const path = `${folder}/${entry.name}`
      if (entry.isDirectory()) {
        return files(path, keep)
      }
      return keep(path) ? [path] : []
    })
    .toSorted()
}

function utilityOf(name: string): string {
  let depth = 0
  let start = 0
  for (const [index, letter] of name.split('').entries()) {
    depth += Number('[('.includes(letter)) - Number('])'.includes(letter))
    start = letter === ':' && depth === 0 ? index + 1 : start
  }
  return name.slice(start).replace(/^!/, '').replace(/!$/, '')
}

function lineAt(text: string, index: number): number {
  return text.slice(0, index).split('\n').length
}

function motionIn(path: string): MotionProblem[] {
  const text = read(path)
  const found: MotionProblem[] = []
  for (const match of text.matchAll(/[^\s"'`{}]+/g)) {
    const utility = utilityOf(match[0])
    for (const { rule, wrong, text: say } of RULES) {
      if (wrong.test(utility)) {
        found.push({
          rule,
          path,
          line: lineAt(text, match.index),
          text: say(utility),
        })
      }
    }
  }
  return found
}

function disabledWhileWaiting(path: string): MotionProblem[] {
  const text = read(path)
  return [...text.matchAll(DISABLED)]
    .filter(([, value = '']) => WAITING.test(value))
    .map((match) => ({
      rule: 'disabled-while-busy',
      path,
      line: lineAt(text, match.index),
      text: `\`disabled={${match[1] ?? ''}}\` greys the button out and takes it from the keyboard while it works. Use \`busy={${match[1] ?? ''}}\` instead: the button shows a spinner, keeps its width and the focus, and ignores more presses.`,
    }))
}

export function motionProblems(): MotionProblem[] {
  if (!hasOwnMotion()) {
    return []
  }
  const parts = PARTS.flatMap((folder) =>
    files(folder, (path) => /\.tsx?$/.test(path)),
  )
  const screens = files(
    SCREENS,
    (path) =>
      path.endsWith('.tsx') &&
      !path.startsWith(`${PARTS[0]}/`) &&
      !path.endsWith('.test.tsx'),
  )
  return [...parts.flatMap(motionIn), ...screens.flatMap(disabledWhileWaiting)]
}
