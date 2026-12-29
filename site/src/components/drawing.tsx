export type Art = {
  size: number[]
  well: { x: number; y: number; depth: number; width: number; far: number; near: number }
  button: number
  weight: number
  rows: number[]
  bright: number
  headline: string
  sentence: string
}

const paper = 'var(--background)'

type Point = [number, number]

function curve(points: Point[]) {
  return points
    .slice(1)
    .map(([x, y], index) => {
      const [nextX, nextY] = points[index + 2] ?? [x, y]
      return `Q${x.toFixed(1)} ${y.toFixed(1)} ${((x + nextX) / 2).toFixed(1)} ${((y + nextY) / 2).toFixed(1)}`
    })
    .join('')
}

function ribbons({ size, well, rows, bright, weight }: Art) {
  const width = size[0]
  const step = width / 60
  const columns = Array.from({ length: 173 }, (_, index) => well.x + (index - 86) * step)
  const bottom = size[1] * 3

  return rows.map(row => {
    const reach = row < well.y ? well.far : well.near
    const depth = columns.map(
      x => 1 / (1 + ((x - well.x) / well.width) ** 2 + ((row - well.y) / reach) ** 2) ** 1.25,
    )
    const rise = Math.min(1, Math.max(0, (row - bright) / 150))
    const strength = 0.15 + 0.8 * rise * rise * (3 - 2 * rise)
    const top = columns.map((x, index): Point => [x, row + well.depth * depth[index]])
    const under = top
      .map(([x, y], index): Point => [x, y + weight * (1 + strength * (1.1 + 10.5 * depth[index] ** 1.15))])
      .reverse()
    const edge = `M${top[0].join(' ')}${curve(top)}`

    return {
      row,
      strength,
      cover: `${edge}V${bottom}H${columns[0]}Z`,
      ribbon: `${edge}L${under[0].join(' ')}${curve(under)}Z`,
    }
  })
}

export function Drawing({ art, className }: { art: Art; className: string }) {
  return (
    <svg className={className} viewBox={`0 0 ${art.size.join(' ')}`} aria-hidden="true">
      {ribbons(art).map(({ row, strength, cover, ribbon }) => (
        <g key={row}>
          <path d={cover} fill={paper} />
          <path d={ribbon} fill="#eaf0ff" fillOpacity={strength.toFixed(2)} />
        </g>
      ))}
      <path d={art.headline} fill="#fff" />
      <path d={art.sentence} fill="#dfe8fc" />
    </svg>
  )
}
