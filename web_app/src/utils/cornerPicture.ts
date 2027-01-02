// The little map of the blocks at a corner or at an address (#6107), worked out from the Census Bureau's own lines: where each
// block, street name and number goes in a square picture. Nothing is asked for here.
import type { components } from '../lib/api.types'

export type FoundPlace = components['schemas']['FoundPlace']
export type FoundBlock = components['schemas']['FoundBlock']

/** A block's streets alone, from "the Census block bounded by 6th St, 7th St and 19th Ave". */
export const streetsOf = (name: string) => name.replace(/^the Census block (?:bounded by|along) /, '')

/** The picture is this many units wide and high; north is up. */
export const SIZE = 400
type XY = [number, number]

export interface Picture {
  blocks: { geoid: string; path: string; /** Where its number goes: inside it and inside the picture. */ at: XY }[]
  streets: { name: string; path: string }[]
  labels: { name: string; at: XY; angle: number }[]
  corner: XY | null
}

const METERS = 111_320
const NUMBERED = /^(?:(?:State|US|Co|County|Old) )*(?:Hwy|Rte|Rd|Highway|Route) \d+/
const inside = ([x, y]: XY, ring: XY[]) => {
  let yes = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i]!
    const [xj, yj] = ring[j]!
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) yes = !yes
  }
  return yes
}
const write = (points: XY[]) => points.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('')

/** How many metres the picture shows each way from its middle: enough to see the blocks, never so far that names crowd. */
function reach(place: FoundPlace, meters: (p: number[]) => XY): number {
  const far = (points: XY[]) => Math.max(...points.map(([x, y]) => Math.max(Math.abs(x), Math.abs(y))))
  if (place.corner) return Math.min(300, Math.max(90, 1.5 * far(place.blocks.map((b) => meters([b.longitude, b.latitude])))))
  return Math.min(380, Math.max(70, 1.15 * far((place.blocks[0]!.outline ?? []).flat().map(meters))))
}

/** Null when there are no outlines to draw. */
export function pictureOf(place: FoundPlace): Picture | null {
  const first = place.blocks?.[0]
  if (!first || !place.blocks!.every((b) => b.outline?.length)) return null
  const [lon, lat] = place.corner ?? [first.longitude, first.latitude]
  const meters = (p: number[]): XY => [(p[0]! - lon!) * METERS * Math.cos((lat! * Math.PI) / 180), (p[1]! - lat!) * METERS]
  const scale = SIZE / 2 / reach(place, meters)
  const draw = (p: number[]): XY => {
    const [x, y] = meters(p)
    return [SIZE / 2 + x * scale, SIZE / 2 - y * scale]
  }

  const blocks = place.blocks!.map((b) => {
    const rings = b.outline!.map((ring) => ring.map(draw))
    const grid: XY[] = []
    for (let x = 30; x <= SIZE - 30; x += 10) for (let y = 30; y <= SIZE - 30; y += 10) if (rings.some((r) => inside([x, y], r))) grid.push([x, y])
    const middle: XY = [0, 1].map((i) => grid.reduce((sum, p) => sum + p[i]!, 0) / (grid.length || 1)) as XY
    const at = grid.sort((a, c) => Math.hypot(a[0] - middle[0], a[1] - middle[1]) - Math.hypot(c[0] - middle[0], c[1] - middle[1]))[0]
    return { geoid: b.geoid, path: rings.map((r) => `${write(r)}Z`).join(''), at: at ?? draw([b.longitude, b.latitude]) }
  })

  const streets = (place.streets ?? []).map((s) => ({ name: s.name, lines: s.lines.map((l) => l.map(draw)) }))
  // Each name goes where it is clear of the numbers and of the other names; one with no room is left off the picture.
  const corner = place.corner ? draw(place.corner) : null
  const taken: { at: XY; room: number }[] = blocks.map((b) => ({ at: b.at, room: 27 }))
  if (corner) taken.push({ at: corner, room: 18 })
  const named = (name: string) => (place.blocks!.some((b) => b.name?.includes(name)) ? 1 : 0)
  // A route number on a road that has a name as well would print over it.
  const shown = streets.filter((s) => named(s.name) || !NUMBERED.test(s.name))
  const labels: Picture['labels'] = []
  for (const s of shown.sort((a, b) => named(b.name) - named(a.name))) {
    const half = s.name.length * 3.6
    let best: { at: XY; angle: number; clear: number } | null = null
    /** Points along the written name, so two names never cross. */
    const along = (at: XY, angle: number): XY[] =>
      [-1, -0.5, 0, 0.5, 1].map((k) => [at[0] + Math.cos((angle * Math.PI) / 180) * half * k, at[1] + Math.sin((angle * Math.PI) / 180) * half * k])
    for (const line of s.lines) {
      for (let i = 1; i < line.length; i++) {
        const [a, b] = [line[i - 1]!, line[i]!]
        let angle = (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI
        if (angle > 90) angle -= 180
        if (angle <= -90) angle += 180
        const [w, h] = [Math.abs(Math.cos((angle * Math.PI) / 180)) * half + 8, Math.abs(Math.sin((angle * Math.PI) / 180)) * half + 8]
        const steps = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 12))
        for (let k = 0; k <= steps; k++) {
          const at: XY = [a[0] + ((b[0] - a[0]) * k) / steps, a[1] + ((b[1] - a[1]) * k) / steps]
          if (at[0] < w || at[0] > SIZE - w || at[1] < h || at[1] > SIZE - h) continue
          const clear = Math.min(...along(at, angle).flatMap((p) => taken.map((t) => Math.hypot(t.at[0] - p[0], t.at[1] - p[1]) - t.room)))
          if (!best || clear > best.clear) best = { at, angle, clear }
        }
      }
    }
    if (best && best.clear >= 0) {
      labels.push({ name: s.name, at: best.at, angle: best.angle })
      taken.push(...along(best.at, best.angle).map((at) => ({ at, room: 17 })))
    }
  }
  return {
    blocks,
    streets: streets.map((s) => ({ name: s.name, path: s.lines.map(write).join('') })),
    labels,
    corner,
  }
}
