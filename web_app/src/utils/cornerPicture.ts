// What the map of the blocks at a corner or at an address shows (#6107): how far it reaches, and where each block's number goes.
// Worked out from the Census Bureau's own outlines. Nothing is asked for here.
import type { components } from '../lib/api.types'

export type FoundPlace = components['schemas']['FoundPlace']
export type FoundBlock = components['schemas']['FoundBlock']

/** A block's streets alone, from "the Census block bounded by 6th St, 7th St and 19th Ave". */
export const streetsOf = (name: string) => name.replace(/^the Census block (?:bounded by|along) /, '')

type XY = [number, number]
/** Latitude, longitude: the order the map wants. */
export type LatLon = [number, number]

export interface FoundView {
  /** South-west and north-east corners of what the map must show. */
  box: [LatLon, LatLon]
  blocks: { geoid: string; rings: LatLon[][]; /** Where its number goes: inside it, and inside the box. */ at: LatLon }[]
  corner: LatLon | null
}

const METERS = 111_320
const inside = ([x, y]: XY, ring: XY[]) => {
  let yes = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i]!
    const [xj, yj] = ring[j]!
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) yes = !yes
  }
  return yes
}

/** An address shows its whole block, however big; a corner shows the near part of the blocks that meet there. Null with no outlines. */
export function viewOf(place: FoundPlace): FoundView | null {
  const first = place.blocks?.[0]
  if (!first || !place.blocks!.every((b) => b.outline?.length)) return null
  const [lon, lat] = (place.corner ?? [first.longitude, first.latitude]) as XY
  const east = METERS * Math.cos((lat * Math.PI) / 180)
  const meters = (p: number[]): XY => [(p[0]! - lon) * east, (p[1]! - lat) * METERS]
  const back = ([x, y]: XY): LatLon => [lat + y / METERS, lon + x / east]

  const shapes = place.blocks!.map((b) => ({ b, rings: b.outline!.map((ring) => ring.map(meters)) }))
  let [west, south, right, north] = [0, 0, 0, 0]
  if (place.corner) {
    const far = Math.max(...place.blocks!.flatMap((b) => meters([b.longitude, b.latitude]).map(Math.abs)))
    const reach = Math.min(300, Math.max(90, 1.5 * far))
    ;[west, south, right, north] = [-reach, -reach, reach, reach]
  } else {
    const points = shapes.flatMap((s) => s.rings.flat())
    const [xs, ys] = [points.map((p) => p[0]), points.map((p) => p[1])]
    ;[west, south, right, north] = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]
  }

  const blocks = shapes.map(({ b, rings }) => {
    const grid: XY[] = []
    // A little in from the edge, so a number is never cut off.
    for (let i = 2; i <= 38; i++) {
      for (let j = 2; j <= 38; j++) {
        const at: XY = [west + ((right - west) * i) / 40, south + ((north - south) * j) / 40]
        if (rings.some((r) => inside(at, r))) grid.push(at)
      }
    }
    const middle = [0, 1].map((i) => grid.reduce((sum, p) => sum + p[i]!, 0) / (grid.length || 1)) as XY
    const from = (p: XY) => Math.hypot(p[0] - middle[0], p[1] - middle[1])
    const at = grid.length ? back(grid.reduce((a, c) => (from(c) < from(a) ? c : a))) : ([b.latitude, b.longitude] as LatLon)
    return { geoid: b.geoid, rings: b.outline!.map((ring) => ring.map((p) => [p[1]!, p[0]!] as LatLon)), at }
  })
  return { box: [back([west, south]), back([right, north])], blocks, corner: place.corner ? [lat, lon] : null }
}
