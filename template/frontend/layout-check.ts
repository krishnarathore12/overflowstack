import type { Page } from '@playwright/test'
import { z } from 'zod'

const LARGEST_ICON = 24
const MUCH_SMALLER = 0.6
const SQUASHED = 0.7
const SLACK = 2
const LEAST_OVERLAP = 4
const OPAQUE = 0.9
const MOST_PER_RULE = 20
const SHOWN_LETTERS = 40
const NOT_SHOWN = 'script, style, noscript, template, option, svg, title'

const brokenLayoutSchema = z.array(
  z.object({ rule: z.string(), where: z.string(), text: z.string() }),
)

type BrokenLayout = z.infer<typeof brokenLayoutSchema>
type Box = { left: number; right: number; top: number; bottom: number }
type Line = { text: Text; element: Element; box: Box; seen: Box }

const ancestors = (element: Element): Element[] => {
  const found: Element[] = []
  for (
    let current: Element | null = element;
    current !== null;
    current = current.parentElement
  ) {
    found.push(current)
  }
  return found
}

const px = (value: string): number => Number.parseFloat(value) || 0

const clips = (element: Element): { x: boolean; y: boolean } => {
  const { overflowX, overflowY } = getComputedStyle(element)
  return { x: overflowX !== 'visible', y: overflowY !== 'visible' }
}

const isShown = (element: Element): boolean =>
  element.checkVisibility({
    opacityProperty: true,
    visibilityProperty: true,
    contentVisibilityAuto: true,
  })

const within = (box: Box, limit: Box): Box => ({
  left: Math.max(box.left, limit.left),
  right: Math.min(box.right, limit.right),
  top: Math.max(box.top, limit.top),
  bottom: Math.min(box.bottom, limit.bottom),
})

const isEmpty = ({ left, right, top, bottom }: Box): boolean =>
  right - left < 1 || bottom - top < 1

const selectorOf = (element: Element): string => {
  const steps: string[] = []
  let current: Element | null = element
  while (current !== null && current !== document.body) {
    const { id } = current
    const name = `#${CSS.escape(id)}`
    if (
      id !== '' &&
      !/^radix-|[:«»]|^_r_/.test(id) &&
      document.querySelectorAll(name).length === 1
    ) {
      return [name, ...steps].join(' > ')
    }
    const tag = current.localName
    const alike = [...(current.parentElement?.children ?? [])].filter(
      ({ localName }) => localName === tag,
    )
    steps.unshift(
      alike.length > 1
        ? `${tag}:nth-of-type(${alike.indexOf(current) + 1})`
        : tag,
    )
    current = current.parentElement
  }
  return steps.join(' > ')
}

const isForScreenReaders = (element: Element): boolean =>
  ancestors(element).some((each) => {
    const { width, height } = each.getBoundingClientRect()
    const style = getComputedStyle(each)
    return (
      style.position === 'absolute' &&
      style.overflow !== 'visible' &&
      width <= 1 &&
      height <= 1
    )
  })

const sizeOf = (element: Element): { width: number; height: number } => {
  const { width, height } = getComputedStyle(element)
  return { width: px(width), height: px(height) }
}

const askedSize = (drawing: SVGElement, parent: Element) => {
  const style = getComputedStyle(parent)
  const host = document.createElement('div')
  const inside = {
    width: parent.clientWidth - px(style.paddingLeft) - px(style.paddingRight),
    height:
      parent.clientHeight - px(style.paddingTop) - px(style.paddingBottom),
  }
  host.style.cssText = `position:absolute;visibility:hidden;font-size:${style.fontSize};width:${inside.width}px;height:${inside.height}px`
  const written = `${drawing.getAttribute('class')} ${drawing.getAttribute('style')}`
  for (const [name] of written.matchAll(/--[\w-]+/g)) {
    host.style.setProperty(name, style.getPropertyValue(name))
  }
  const copy = drawing.cloneNode(false)
  host.append(copy)
  document.body.append(host)
  const size = copy instanceof Element ? sizeOf(copy) : inside
  host.remove()
  return size
}

const drawings = (): BrokenLayout =>
  [...document.querySelectorAll('svg')]
    .filter((drawing) => isShown(drawing) && !isForScreenReaders(drawing))
    .flatMap((drawing) => {
      const parent = drawing.parentElement
      if (parent === null || parent.closest('svg') !== null) {
        return []
      }
      const drawn = sizeOf(drawing)
      const asked = askedSize(drawing, parent)
      if (Math.min(asked.width, asked.height) <= 0) {
        return []
      }
      const wide = drawn.width / asked.width
      const high = drawn.height / asked.height
      const isIcon = Math.max(asked.width, asked.height) <= LARGEST_ICON
      const broken = isIcon
        ? Math.min(wide / high, high / wide) < SQUASHED
        : Math.min(wide, high) < MUCH_SMALLER
      return broken
        ? [
            {
              rule: 'drawing-shrunk',
              where: selectorOf(drawing),
              text: `a drawing asks for ${Math.round(asked.width)} by ${Math.round(asked.height)} pixels and is shown at ${Math.round(drawn.width)} by ${Math.round(drawn.height)}`,
            },
          ]
        : []
    })

const seenPart = (element: Element, box: Box): Box =>
  ancestors(element)
    .filter((each) => each !== document.documentElement)
    .reduce((seen, each) => {
      const { x, y } = clips(each)
      const limit = each.getBoundingClientRect()
      return within(seen, {
        left: x ? limit.left : -Infinity,
        right: x ? limit.right : Infinity,
        top: y ? limit.top : -Infinity,
        bottom: y ? limit.bottom : Infinity,
      })
    }, box)

const linesOf = (text: Text): Line[] => {
  const element = text.parentElement
  if (element === null) {
    return []
  }
  const range = document.createRange()
  range.selectNodeContents(text)
  return [...range.getClientRects()]
    .filter(({ width, height }) => width > 1 && height > 1)
    .map(({ left, right, top, bottom }) => {
      const box = { left, right, top, bottom }
      return { text, element, box, seen: seenPart(element, box) }
    })
}

const everyLine = (): Line[] => {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  const found: Line[] = []
  while (walker.nextNode()) {
    const text = walker.currentNode
    const element = text.parentElement
    if (
      text instanceof Text &&
      element !== null &&
      text.data.trim() !== '' &&
      element.closest(NOT_SHOWN) === null &&
      isShown(element) &&
      !isForScreenReaders(element)
    ) {
      found.push(...linesOf(text))
    }
  }
  return found
}

const quoted = ({ text }: Line): string => {
  const words = text.data.trim().replaceAll(/\s+/g, ' ')
  return words.length > SHOWN_LETTERS
    ? `"${words.slice(0, SHOWN_LETTERS)}…"`
    : `"${words}"`
}

const canScroll = (element: Element): boolean =>
  ancestors(element).some(
    (each) =>
      each !== document.body &&
      each !== document.documentElement &&
      /auto|scroll/.test(getComputedStyle(each).overflowX),
  )

const blockOf = (element: Element): Element =>
  ancestors(element).find(
    (each) => !/^(?:inline|contents)$/.test(getComputedStyle(each).display),
  ) ?? element

const runsOut = (line: Line): BrokenLayout => {
  const block = blockOf(line.element)
  const { x, y } = clips(block)
  const limit = block.getBoundingClientRect()
  const sideways = Math.max(
    line.box.right - limit.right,
    limit.left - line.box.left,
  )
  const middle = (line.box.top + line.box.bottom) / 2
  const below = middle - limit.bottom
  const by = Math.round(!x && sideways > SLACK ? sideways : below)
  return isEmpty(line.seen) ||
    canScroll(block) ||
    ((x || sideways <= SLACK) && (y || below <= SLACK))
    ? []
    : [
        {
          rule: 'text-runs-out',
          where: selectorOf(block),
          text: `${quoted(line)} runs ${by} pixels out of its own box`,
        },
      ]
}

const cutOff = (line: Line): BrokenLayout => {
  if (isEmpty(line.seen)) {
    return []
  }
  let sideways = true
  let upright = true
  for (const each of ancestors(line.element)) {
    const style = getComputedStyle(each)
    if (
      each === document.body ||
      style.textOverflow === 'ellipsis' ||
      style.webkitLineClamp !== 'none'
    ) {
      return []
    }
    sideways &&= !/auto|scroll/.test(style.overflowX)
    upright &&= !/auto|scroll/.test(style.overflowY)
    const limit = each.getBoundingClientRect()
    const by = Math.max(
      line.box.right - limit.right,
      limit.left - line.box.left,
    )
    const shown = within(line.box, {
      left: -Infinity,
      right: Infinity,
      top: limit.top,
      bottom: limit.bottom,
    })
    const part = (shown.bottom - shown.top) / (line.box.bottom - line.box.top)
    if (
      (sideways && style.overflowX !== 'visible' && by > SLACK) ||
      (upright && style.overflowY !== 'visible' && part < SQUASHED)
    ) {
      return [
        {
          rule: 'text-cut-off',
          where: selectorOf(each),
          text: `${quoted(line)} is cut off, without an ellipsis`,
        },
      ]
    }
  }
  return []
}

const isSolid = (element: Element): boolean => {
  const { backgroundColor, backgroundImage } = getComputedStyle(element)
  const alpha = /[/,]\s*([\d.]+)(%?)\s*\)$/.exec(
    backgroundColor.startsWith('rgb(') ? '' : backgroundColor,
  )
  const amount = Number(alpha?.[1] ?? 1) / (alpha?.[2] === '%' ? 100 : 1)
  const isClear = backgroundColor === 'rgba(0, 0, 0, 0)'
  return (!isClear && amount >= OPAQUE) || backgroundImage !== 'none'
}

const isOnItsOwn = (line: Line, other: Line): boolean =>
  ancestors(line.element)
    .filter((each) => !each.contains(other.element))
    .some(
      (each) =>
        isSolid(each) || /fixed|sticky/.test(getComputedStyle(each).position),
    )

const letters = ({ seen }: Line): Box => {
  const quarter = (seen.bottom - seen.top) / 4
  return { ...seen, top: seen.top + quarter, bottom: seen.bottom - quarter }
}

const onTop = (lines: Line[]): BrokenLayout => {
  const sorted = lines
    .filter(({ seen }) => !isEmpty(seen))
    .toSorted((one, two) => one.seen.top - two.seen.top)
  return sorted.flatMap((line, index) => {
    const mine = letters(line)
    for (const other of sorted.slice(index + 1)) {
      if (other.seen.top > mine.bottom) {
        break
      }
      const shared = within(mine, letters(other))
      if (
        other.text !== line.text &&
        shared.right - shared.left > LEAST_OVERLAP &&
        shared.bottom - shared.top > SLACK &&
        !isOnItsOwn(line, other) &&
        !isOnItsOwn(other, line)
      ) {
        return [
          {
            rule: 'text-on-text',
            where: selectorOf(other.element),
            text: `${quoted(other)} lies on top of ${quoted(line)}`,
          },
        ]
      }
    }
    return []
  })
}

const once = (found: BrokenLayout): BrokenLayout =>
  [...new Map(found.map((each) => [each.where, each])).values()].slice(
    0,
    MOST_PER_RULE,
  )

const measure = (): BrokenLayout => {
  const lines = everyLine()
  const inPlace = lines.filter((line) => runsOut(line).length === 0)
  return [
    ...once(drawings()),
    ...once(lines.flatMap(runsOut)),
    ...once(lines.flatMap(cutOff)),
    ...once(onTop(inPlace)),
  ]
}

const values = {
  LARGEST_ICON,
  MUCH_SMALLER,
  SQUASHED,
  SLACK,
  LEAST_OVERLAP,
  OPAQUE,
  MOST_PER_RULE,
  SHOWN_LETTERS,
  NOT_SHOWN,
}
const steps = {
  ancestors,
  px,
  clips,
  isShown,
  within,
  isEmpty,
  selectorOf,
  isForScreenReaders,
  sizeOf,
  askedSize,
  drawings,
  seenPart,
  linesOf,
  everyLine,
  quoted,
  canScroll,
  blockOf,
  runsOut,
  cutOff,
  isSolid,
  isOnItsOwn,
  letters,
  onTop,
  once,
  measure,
}
const inThePage = [
  ...Object.entries(values).map(
    ([name, value]) => `const ${name} = ${JSON.stringify(value)}`,
  ),
  ...Object.entries(steps).map(
    ([name, step]) => `const ${name} = ${step.toString()}`,
  ),
  'measure()',
].join('\n')

export async function brokenLayout(page: Page): Promise<BrokenLayout> {
  return brokenLayoutSchema.parse(await page.evaluate(`{\n${inThePage}\n}`))
}
