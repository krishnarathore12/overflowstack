import { type RefObject, useEffect, useRef } from 'react'

const CAMERA = 0.85
const NEAR = 1.6
const NEAR_FADE = 1.1
const FAR = 12
const FAR_FADE = 1.4
const HILL = 0.68
const HILL_DEPTH = 6.5
const TERRACE = 0.12
const BUCKET = 3
const SIDE = 480
const STRIDE = 3
const WIDE = SIDE * 2 + 1
const LINES = 240
const PANE = 40
const GUTTER = 4
const PANE_START = -12
const LEVELS = 5
const HEATS = 4
const SCROLL_LINES_PER_SECOND = 0.5
const RISE_SECONDS = 2.2
const RISE_DELAY_SECONDS = 0.25
const RIPPLE_SECONDS = 5

const BLANK = 0
const DIM = 1
const MID = 2
const LIGHT = 3
const PROOF = 4
const EMPTY = 5

const BACKGROUND = [12, 13, 14]
const GHOST = [48, 52, 57]
const GREYS = [
  [68, 73, 80],
  [102, 108, 115],
  [138, 144, 151],
]
const ORANGE = [244, 128, 36]
const PROOF_STYLE = GREYS.length * HEATS
const GHOST_STYLE = PROOF_STYLE + 1
const STYLES = GHOST_STYLE + 1

type Spot = {
  x: number
  z: number
}

type Ripple = Spot & {
  born: number
}

type Scene = {
  time: number
  rise: number
  glow: number
  scroll: number
  touch: Spot & { strength: number }
  ripples: Ripple[]
}

type View = {
  width: number
  height: number
  focal: number
  horizon: number
  crest: number
  step: number
  growth: number
  rows: number
}

type Ridge = {
  x: number
  z: number
  height: number
  wide: number
  deep: number
  pace: number
}

const ridges: Ridge[] = [
  { x: 1.5, z: 5.5, height: 0.26, wide: 1.1, deep: 1.1, pace: 0.21 },
  { x: -3.6, z: 8.6, height: 0.36, wide: 2.1, deep: 1.0, pace: 0.17 },
  { x: 4.1, z: 9.3, height: 0.33, wide: 2.5, deep: 0.9, pace: 0.26 },
  { x: -2.3, z: 4.1, height: 0.2, wide: 1.2, deep: 0.8, pace: 0.31 },
  { x: 2.9, z: 3.6, height: 0.18, wide: 1.4, deep: 0.7, pace: 0.19 },
  { x: -6.2, z: 10.6, height: 0.3, wide: 2.2, deep: 1.2, pace: 0.23 },
  { x: 6.4, z: 6.8, height: 0.24, wide: 1.6, deep: 1.4, pace: 0.28 },
]

function clamp(value: number, least: number, most: number): number {
  return Math.max(least, Math.min(most, value))
}

function mix(from: number, to: number, amount: number): number {
  return from + (to - from) * amount
}

function jitter(column: number, row: number): number {
  const value = Math.sin(column * 127.1 + row * 311.7) * 43758.5453
  return value - Math.floor(value)
}

function blend(from: number[], to: number[], amount: number): number[] {
  return from.map((channel, index) => mix(channel, to[index], amount))
}

function paint(style: number, level: number): string {
  const flat =
    style === GHOST_STYLE
      ? GHOST
      : style === PROOF_STYLE
        ? ORANGE
        : blend(GREYS[Math.floor(style / HEATS)], ORANGE, (style % HEATS) / (HEATS - 1))
  const [red, green, blue] = blend(BACKGROUND, flat, (level + 1) / LEVELS).map(Math.round)
  return `rgb(${red}, ${green}, ${blue})`
}

const paints = Array.from({ length: STYLES * LEVELS }, (_, index) => paint(Math.floor(index / LEVELS), index % LEVELS))

function dice(seed: number): () => number {
  let state = seed
  return () => {
    state = (state + 0x6d2b79f5) | 0
    let value = Math.imul(state ^ (state >>> 15), 1 | state)
    value = (value + Math.imul(value ^ (value >>> 7), 61 | value)) ^ value
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296
  }
}

function writeCode(): { kinds: Uint8Array; ends: Uint8Array } {
  const kinds = new Uint8Array(LINES * WIDE).fill(EMPTY)
  const ends = new Uint8Array(LINES * WIDE)
  const span = PANE + GUTTER
  const first = Math.floor((-SIDE - PANE_START) / span)
  const last = Math.floor((SIDE - PANE_START) / span)

  for (let pane = first; pane <= last; pane += 1) {
    const roll = dice(pane * 7919 + 17)
    const start = PANE_START + pane * span
    let indent = 0
    for (let line = 0; line < LINES; line += 1) {
      const put = (local: number, kind: number, end: boolean) => {
        const column = start + local
        if (column < -SIDE || column > SIDE) return
        kinds[line * WIDE + column + SIDE] = kind
        ends[line * WIDE + column + SIDE] = end ? 1 : 0
      }
      for (let local = 0; local < PANE; local += 1) put(local, BLANK, false)
      put(-2, DIM, true)
      if (roll() < 0.1) continue
      const turn = roll()
      if (turn < 0.24) indent = Math.min(5, indent + 1)
      else if (turn < 0.5) indent = Math.max(0, indent - 1)
      let cursor = indent * 2
      const sort = roll()
      if (sort < 0.12) {
        const length = 8 + Math.floor(roll() * 22)
        for (let cell = 0; cell < length && cursor < PANE; cell += 1, cursor += 1) {
          put(cursor, DIM, cell === length - 1 || cursor === PANE - 1)
        }
        continue
      }
      const proven = sort < 0.19
      const words = 3 + Math.floor(roll() * 7)
      for (let word = 0; word < words; word += 1) {
        const length = 1 + Math.floor(roll() * roll() * 8)
        if (cursor + length > PANE) break
        const pick = roll()
        const tone = proven || pick < 0.05 ? PROOF : pick < 0.3 ? DIM : pick < 0.8 ? MID : LIGHT
        for (let cell = 0; cell < length; cell += 1, cursor += 1) put(cursor, tone, cell === length - 1)
        if (roll() < 0.22) cursor += 1
      }
    }
  }
  return { kinds, ends }
}

const code = writeCode()
const heights = new Float32Array(WIDE)
const heats = new Float32Array(WIDE)

function viewFor(width: number, height: number, crest: number): View {
  const focal = clamp(Math.max(width * 0.9, (height - crest) * 1.9), 760, 1500)
  const horizon = crest - (focal * (CAMERA - HILL - 0.05)) / HILL_DEPTH
  const unit = clamp(1272 / focal, 0.85, 1.7)
  const growth = 1 + 0.02 * unit
  const rows = Math.ceil(Math.log(FAR / NEAR) / Math.log(growth)) + 1
  return { width, height, focal, horizon, crest, step: 0.03 * unit, growth, rows }
}

function terraced(height: number): number {
  const level = height / TERRACE
  const floor = Math.floor(level)
  const part = level - floor
  const eased = part < 0.5 ? 2 * part * part : 1 - 2 * (1 - part) ** 2
  return mix(height, (floor + eased) * TERRACE, 0.55)
}

function calmSurface(x: number, z: number, scene: Scene): number {
  const time = scene.time
  const mound = Math.exp(-((x / 1.9) ** 2) - ((z - HILL_DEPTH) / 2) ** 2)
  let height = HILL * (0.15 + 0.85 * scene.rise) * mound
  for (const ridge of ridges) {
    const away = (z - ridge.z) / ridge.deep
    if (away > 2.6 || away < -2.6) continue
    const swing = 1 + 0.14 * Math.sin(time * ridge.pace + ridge.x)
    height += ridge.height * swing * Math.exp(-(((x - ridge.x) / ridge.wide) ** 2) - away * away)
  }
  const swells =
    0.09 * Math.sin(0.9 * x + 0.5 * z + time * 0.3) +
    0.07 * Math.sin(-0.6 * x + 1.1 * z + time * 0.22 + 1.3) +
    0.04 * Math.sin(1.7 * x - 0.4 * z + time * 0.4 + 4) +
    0.025 * Math.sin(3.1 * x + 2.3 * z - time * 0.5)
  return terraced(height + swells * (1 - 0.7 * mound))
}

let warmth = 0

function surface(x: number, z: number, scene: Scene): number {
  const { touch, ripples, time } = scene
  let height = calmSurface(x, z, scene)
  warmth = 0
  if (touch.strength > 0.01) {
    const pull = touch.strength * Math.exp(-(((x - touch.x) / 0.75) ** 2) - ((z - touch.z) / 1.1) ** 2)
    height += 0.26 * pull
    warmth = pull
  }
  for (const ripple of ripples) {
    const age = time - ripple.born
    const gap = Math.hypot(x - ripple.x, (z - ripple.z) * 0.8) - age * 2.2
    const ring = Math.exp(-age * 0.9) * Math.exp(-((gap / 0.7) ** 2))
    height += 0.16 * ring * Math.cos(gap * 3.2)
    if (ring * 1.3 > warmth) warmth = ring * 1.3
  }
  return height
}

function spotUnder(view: View, scene: Scene, left: number, top: number): Spot | null {
  if (left < 0 || left > view.width || top > view.height || top < view.crest - 60) return null
  const across = (left - view.width / 2) / view.focal
  for (let z = NEAR; z <= FAR; z += 0.1) {
    const x = across * z
    const shown = view.horizon + ((CAMERA - calmSurface(x, z, scene)) * view.focal) / z
    if (shown <= top) return { x, z }
  }
  return null
}

function draw(context: CanvasRenderingContext2D, view: View, scene: Scene): void {
  const { width, height, focal, horizon, crest, step, growth, rows } = view
  const centre = width / 2
  const fadeSpan = (height - crest) * 0.35
  const skyline = new Float32Array(Math.ceil(width / BUCKET) + 2).fill(height)
  const paths = paints.map(() => new Path2D())
  const shift = Math.floor(scene.scroll)
  const slide = scene.scroll - shift
  context.clearRect(0, 0, width, height)

  for (let row = 0; row < rows; row += 1) {
    const z = NEAR * growth ** (row - slide)
    const line = (((row + shift) % LINES) + LINES) % LINES
    const scale = focal / z
    const reach = Math.min(SIDE, Math.ceil((Math.ceil(centre / scale / step) + 1) / STRIDE) * STRIDE)
    for (let column = -reach; column <= reach; column += STRIDE) {
      heights[column + SIDE] = surface(column * step, z, scene)
      heats[column + SIDE] = warmth
    }
    const pitch = CAMERA * scale * (growth - 1)
    const half = clamp(pitch * 0.2, 0.42, 2.2)
    const dot = clamp(half * 0.7, 0.4, 1)
    const depth = clamp((z - NEAR) / NEAR_FADE, 0, 1) * clamp((FAR - z) / FAR_FADE, 0, 1) * scene.glow
    let earlierLeft = 0
    let earlierTop = 0
    let earlierLift = 0
    let earlierWarmth = 0
    let earlierHidden = true

    for (let column = -reach; column <= reach; column += 1) {
      const x = column * step
      const before = Math.floor((column + SIDE) / STRIDE) * STRIDE
      const part = (column + SIDE - before) / STRIDE
      const after = Math.min(before + STRIDE, reach + SIDE)
      const y = mix(heights[before], heights[after], part)
      const heat = mix(heats[before], heats[after], part)
      const left = centre + x * scale
      const top = horizon + (CAMERA - y) * scale
      const bucket = clamp(Math.round(left / BUCKET), 0, skyline.length - 1)
      const hidden = top > skyline[bucket] + 1
      const lift = clamp((y + 0.25) / (HILL + 0.4), 0, 1)

      if (column > -reach) {
        const first = Math.max(0, Math.ceil(earlierLeft / BUCKET))
        const last = Math.min(skyline.length - 1, Math.floor(left / BUCKET))
        for (let between = first; between <= last; between += 1) {
          const along = (between * BUCKET - earlierLeft) / (left - earlierLeft)
          const edge = mix(earlierTop, top, along)
          if (edge < skyline[between]) skyline[between] = edge
        }

        const cell = line * WIDE + column - 1 + SIDE
        const kind = code.kinds[cell]
        const seen = !hidden && !earlierHidden && earlierTop <= height && left >= 0 && earlierLeft <= width
        if (seen && kind !== EMPTY) {
          const fade = depth * clamp((height - earlierTop) / fadeSpan, 0, 1) * (0.4 + 0.6 * earlierLift)
          const level = Math.min(LEVELS - 1, Math.floor(fade * LEVELS * 1.15))
          if (fade >= 0.07) {
            if (kind === BLANK) {
              paths[GHOST_STYLE * LEVELS + level].rect(earlierLeft - dot, earlierTop - dot, dot * 2, dot * 2)
            } else {
              const lit = kind === PROOF && scene.rise >= 0.15 + 0.8 * jitter(column, line)
              const warm = Math.min(HEATS - 1, Math.floor(earlierWarmth * HEATS))
              const tone = kind === PROOF ? MID : kind
              const style = lit || warm === HEATS - 1 ? PROOF_STYLE : (tone - 1) * HEATS + warm
              const until = code.ends[cell] === 1 ? 0.55 : 1
              const right = mix(earlierLeft, left, until)
              const rightTop = mix(earlierTop, top, until)
              const path = paths[style * LEVELS + level]
              path.moveTo(earlierLeft, earlierTop - half)
              path.lineTo(right, rightTop - half)
              path.lineTo(right, rightTop + half)
              path.lineTo(earlierLeft, earlierTop + half)
              path.closePath()
            }
          }
        }
      }
      earlierLeft = left
      earlierTop = top
      earlierLift = lift
      earlierWarmth = heat
      earlierHidden = hidden
    }
  }

  paths.forEach((path, index) => {
    context.fillStyle = paints[index]
    context.fill(path)
  })
}

type HeroWaveProps = {
  ground: RefObject<HTMLElement | null>
  onArrive: () => void
}

export function HeroWave({ ground, onArrive }: HeroWaveProps) {
  const frame = useRef<HTMLDivElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const holder = frame.current
    const surfaceElement = canvas.current
    const context = surfaceElement?.getContext('2d')
    if (!holder || !surfaceElement || !context) return

    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const scene: Scene = {
      time: 0,
      rise: still ? 1 : 0,
      glow: still ? 1 : 0,
      scroll: 0,
      touch: { x: 0, z: HILL_DEPTH, strength: 0 },
      ripples: [],
    }
    let view = viewFor(1, 1, 0)
    let aim: Spot | null = null
    let request = 0
    let earlier = 0
    let onScreen = true
    let arrived = false

    const measure = () => {
      const width = holder.clientWidth
      const height = holder.clientHeight
      const ratio = Math.min(2, window.devicePixelRatio || 1)
      view = viewFor(width, height, (ground.current?.offsetTop ?? height * 0.5) + 12)
      surfaceElement.width = Math.round(width * ratio)
      surfaceElement.height = Math.round(height * ratio)
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
      draw(context, view, scene)
    }

    const arrive = () => {
      if (arrived) return
      arrived = true
      onArrive()
    }

    const step = (now: number) => {
      const passed = earlier === 0 ? 0 : Math.min(0.05, (now - earlier) / 1000)
      earlier = now
      scene.time += passed
      const progress = clamp((scene.time - RISE_DELAY_SECONDS) / RISE_SECONDS, 0, 1)
      scene.rise = 1 - (1 - progress) ** 3
      scene.glow = clamp(scene.time / 0.7, 0, 1)
      scene.scroll += passed * SCROLL_LINES_PER_SECOND
      if (progress >= 1) arrive()

      const follow = 1 - Math.exp(-passed * 8)
      if (aim) {
        scene.touch.x = mix(scene.touch.x, aim.x, follow)
        scene.touch.z = mix(scene.touch.z, aim.z, follow)
      }
      scene.touch.strength = mix(scene.touch.strength, aim ? 1 : 0, 1 - Math.exp(-passed * 5))
      scene.ripples = scene.ripples.filter((ripple) => scene.time - ripple.born < RIPPLE_SECONDS)

      draw(context, view, scene)
      if (onScreen) request = requestAnimationFrame(step)
    }

    const spotFor = (event: PointerEvent): Spot | null => {
      const box = holder.getBoundingClientRect()
      return spotUnder(view, scene, event.clientX - box.left, event.clientY - box.top)
    }

    const onMove = (event: PointerEvent) => {
      const spot = spotFor(event)
      if (spot && !aim && scene.touch.strength < 0.05) {
        scene.touch.x = spot.x
        scene.touch.z = spot.z
      }
      aim = spot
    }

    const onPress = (event: PointerEvent) => {
      const spot = spotFor(event)
      if (!spot) return
      scene.ripples = [...scene.ripples.slice(-3), { ...spot, born: scene.time }]
    }

    const onRelease = (event: PointerEvent) => {
      if (event.pointerType !== 'mouse') aim = null
    }

    const onLeave = () => {
      aim = null
    }

    const sizes = new ResizeObserver(measure)
    sizes.observe(holder)
    if (ground.current) sizes.observe(ground.current)

    if (still) {
      measure()
      arrive()
      return () => sizes.disconnect()
    }

    const watcher = new IntersectionObserver(([entry]) => {
      const showing = entry.isIntersecting
      if (showing && !onScreen) {
        earlier = 0
        request = requestAnimationFrame(step)
      }
      onScreen = showing
    })
    watcher.observe(holder)
    window.addEventListener('pointermove', onMove, { passive: true })
    window.addEventListener('pointerdown', onPress, { passive: true })
    window.addEventListener('pointerup', onRelease, { passive: true })
    window.addEventListener('pointercancel', onLeave, { passive: true })
    document.documentElement.addEventListener('pointerleave', onLeave)
    request = requestAnimationFrame(step)

    return () => {
      sizes.disconnect()
      watcher.disconnect()
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerdown', onPress)
      window.removeEventListener('pointerup', onRelease)
      window.removeEventListener('pointercancel', onLeave)
      document.documentElement.removeEventListener('pointerleave', onLeave)
      cancelAnimationFrame(request)
    }
  }, [ground, onArrive])

  return (
    <div ref={frame} className="pointer-events-none absolute inset-0">
      <canvas
        ref={canvas}
        role="img"
        aria-label="Rolling hills covered in rows of short grey dashes, like lines of code seen from far away, with some lines in orange. The hills swell under the pointer and ripple when pressed."
        className="absolute inset-0 h-full w-full"
      />
    </div>
  )
}
