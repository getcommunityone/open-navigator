/**
 * Which way a license plate reader camera faces (#2954), from DeFlock's mapped direction (`facing`, whole degrees
 * clockwise from north, every way the camera points). Pure, so the words, the cone and the Street View link are tested
 * without a map. A camera whose direction isn't mapped gets nothing here: no cone, no words, never a guess.
 */

const WORDS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'] as const

/** A bearing as one of eight compass words ("south" for 165°). */
export function compassWord(degrees: number): string {
  const d = ((degrees % 360) + 360) % 360
  return WORDS[Math.round(d / 45) % 8]
}

/** "Faces south", "Faces east and west", "Faces north, east and south", "Faces 6 ways"; null when unmapped. */
export function facingLine(facing: readonly number[] | null | undefined): string | null {
  if (!facing || facing.length === 0) return null
  const words = [...new Set(facing.map(compassWord))]
  if (words.length === 1) return `Faces ${words[0]}`
  if (facing.length > 3) return `Faces ${facing.length} ways`
  return `Faces ${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

/** "165° from north, as mapped" / "90° and 270° from north, as mapped". */
export function facingDegreesLine(facing: readonly number[] | null | undefined): string | null {
  if (!facing || facing.length === 0) return null
  const ds = facing.map((d) => `${d}°`)
  const list = ds.length === 1 ? ds[0] : `${ds.slice(0, -1).join(', ')} and ${ds[ds.length - 1]}`
  return `${list} from north, as mapped`
}

/** How far the drawn cone reaches on the ground, in metres: about a plate reader's useful range down a street. */
export const CONE_REACH_M = 40
/** Half the drawn cone's width, in degrees either side of the mapped direction. */
export const CONE_HALF_ANGLE = 25
/** Cones are drawn from this zoom (a few blocks across); further out a 40 m cone is a speck. */
export const CONE_ZOOM = 16

const M_PER_DEG_LAT = 111_320

/**
 * The cone a camera's view sweeps on the ground, as [lat, lon] points: the camera's point, then an arc `reachM` metres
 * out from `bearing - halfAngle` to `bearing + halfAngle`. Drawn in metres on the ground, so the bearing stays true at
 * every zoom and latitude. Only the bearing is data; the reach and width are a drawing convention.
 */
export function conePoints(
  lat: number,
  lon: number,
  bearing: number,
  reachM = CONE_REACH_M,
  halfAngle = CONE_HALF_ANGLE,
  steps = 8,
): [number, number][] {
  const mPerDegLon = M_PER_DEG_LAT * Math.cos((lat * Math.PI) / 180)
  const pts: [number, number][] = [[lat, lon]]
  for (let i = 0; i <= steps; i++) {
    const b = ((bearing - halfAngle + (2 * halfAngle * i) / steps) * Math.PI) / 180
    pts.push([lat + (Math.cos(b) * reachM) / M_PER_DEG_LAT, lon + (Math.sin(b) * reachM) / mPerDegLon])
  }
  return pts
}

/** Google Maps Street View at the camera's spot, looking the way it faces (the first way, for a multi-way camera). */
export function streetViewUrl(lat: number, lon: number, heading?: number | null): string {
  const h = heading == null ? '' : `&heading=${((Math.round(heading) % 360) + 360) % 360}`
  return `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat.toFixed(6)},${lon.toFixed(6)}${h}`
}

/** A small compass (SVG markup) with a wedge for each way the camera faces, for the camera card. */
export function compassSvg(facing: readonly number[], color: string, size = 44): string {
  const c = size / 2
  const r = c - 3
  const wedge = (d: number) => {
    const a = ((d - CONE_HALF_ANGLE) * Math.PI) / 180
    const b = ((d + CONE_HALF_ANGLE) * Math.PI) / 180
    const p = (t: number) => `${(c + Math.sin(t) * r).toFixed(1)} ${(c - Math.cos(t) * r).toFixed(1)}`
    return `<path d="M${c} ${c}L${p(a)}A${r} ${r} 0 0 1 ${p(b)}Z" fill="${color}" fill-opacity="0.35" stroke="${color}" stroke-width="1.5"/>`
  }
  return (
    `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">` +
    `<circle cx="${c}" cy="${c}" r="${r}" fill="#ffffff" stroke="#cbd5e1"/>` +
    `<text x="${c}" y="9" font-size="7" text-anchor="middle" fill="#64748b">N</text>` +
    facing.map(wedge).join('') +
    `<circle cx="${c}" cy="${c}" r="3" fill="${color}"/></svg>`
  )
}
