import { readFileSync } from 'node:fs'
import { inflateSync } from 'node:zlib'

const HEADER = 8
const FAINT = 4
const SMALL_PART = 0.01
const CHANNELS: Record<number, number> = { 2: 3, 6: 4 }

type Picture = { width: number; height: number; step: number; pixels: Buffer }

function chunksOf(file: Buffer): { header: Buffer; data: Buffer } {
  const data: Buffer[] = []
  let header: Buffer = Buffer.alloc(0)
  let at = HEADER
  while (at < file.length) {
    const length = file.readUInt32BE(at)
    const kind = file.toString('latin1', at + 4, at + 8)
    const body = file.subarray(at + 8, at + 8 + length)
    if (kind === 'IHDR') {
      header = body
    } else if (kind === 'IDAT') {
      data.push(body)
    }
    at += length + 12
  }
  return { header, data: inflateSync(Buffer.concat(data)) }
}

function nearest(left: number, up: number, corner: number): number {
  const guess = left + up - corner
  const [byLeft, byUp, byCorner] = [left, up, corner].map((value) =>
    Math.abs(guess - value),
  )
  if (Number(byLeft) <= Number(byUp) && Number(byLeft) <= Number(byCorner)) {
    return left
  }
  return Number(byUp) <= Number(byCorner) ? up : corner
}

function read(path: string): Picture {
  const { header, data } = chunksOf(readFileSync(path))
  const width = header.readUInt32BE(0)
  const height = header.readUInt32BE(4)
  const step = CHANNELS[header.readUInt8(9)]
  if (header.readUInt8(8) !== 8 || step === undefined) {
    throw new Error(`${path} is not a picture that the browser takes`)
  }
  const row = width * step
  const pixels = Buffer.alloc(row * height)
  for (let y = 0; y < height; y += 1) {
    const filter = data[y * (row + 1)]
    for (let x = 0; x < row; x += 1) {
      const at = y * row + x
      const left = x >= step ? Number(pixels[at - step]) : 0
      const up = y > 0 ? Number(pixels[at - row]) : 0
      const corner = x >= step && y > 0 ? Number(pixels[at - row - step]) : 0
      const added = [
        0,
        left,
        up,
        Math.floor((left + up) / 2),
        filter === 4 ? nearest(left, up, corner) : 0,
      ][Number(filter)]
      pixels[at] = Number(data[y * (row + 1) + 1 + x]) + Number(added)
    }
  }
  return { width, height, step, pixels }
}

function looksTheSame(one: string, other: string): boolean {
  const [first, second] = [read(one), read(other)]
  if (
    first.width !== second.width ||
    first.height !== second.height ||
    first.step !== second.step
  ) {
    return false
  }
  let different = 0
  for (let at = 0; at < first.pixels.length; at += 1) {
    const by = Math.abs(Number(first.pixels[at]) - Number(second.pixels[at]))
    if (by > FAINT) {
      return false
    }
    different += Number(by > 0)
  }
  return different / first.pixels.length < SMALL_PART
}

const paths = process.argv.slice(2)
const pairs = Array.from({ length: paths.length / 2 }, (_, index) =>
  paths.slice(index * 2, index * 2 + 2),
)
process.stdout.write(
  JSON.stringify(
    pairs.map(([one, other]) => looksTheSame(String(one), String(other))),
  ),
)
