// The reader's home (owner, 2027-01-02): where it is, how far a place is from it, and keeping it. It is kept only when they press
// Save, and only in this browser: we hold no copy. Each account has its own, so signing out takes it off the page.
import type { FoundPlace } from './cornerPicture'

export interface Home {
  lat: number
  lon: number
}

/** The place as it was found, with its block, so that opening it again asks nobody. */
export type SavedHome = Pick<FoundPlace, 'matched' | 'kind' | 'label' | 'home' | 'blocks'>

const key = (account: string | null | undefined) => `communityone:home:${account ?? 'signed-out'}`

export const homeOf = (place: Pick<FoundPlace, 'home'> | null | undefined): Home | null => (place?.home ? { lon: place.home[0]!, lat: place.home[1]! } : null)

export function readHome(account: string | null | undefined): SavedHome | null {
  try {
    const saved = JSON.parse(localStorage.getItem(key(account)) ?? 'null') as SavedHome | null
    return homeOf(saved) && saved?.label && saved.blocks?.[0]?.geoid ? saved : null
  } catch {
    return null
  }
}

/** False when the browser keeps nothing (a private window, or full). */
export function saveHome(account: string | null | undefined, { matched, kind, label, home, blocks }: FoundPlace): boolean {
  try {
    localStorage.setItem(key(account), JSON.stringify({ matched, kind, label, home, blocks } satisfies SavedHome))
    return true
  } catch {
    return false
  }
}

export function forgetHome(account: string | null | undefined): void {
  try {
    localStorage.removeItem(key(account))
  } catch {
    // Nothing was kept.
  }
}

const MILES_PER_DEGREE = 69.0936 // 3,958.8 miles, the Earth's radius the API measures with
type Point = [number, number]

/** Straight-line miles from a home to a place, or to the nearest part of a path. Points are latitude, longitude. */
export function milesFrom(home: Home, place: { lat: number; lon: number; lines?: readonly Point[][] }): number {
  const east = MILES_PER_DEGREE * Math.cos((home.lat * Math.PI) / 180)
  const flat = ([lat, lon]: Point): Point => [(lon - home.lon) * east, (lat - home.lat) * MILES_PER_DEGREE]
  const toPiece = (a: Point, b: Point) => {
    const [dx, dy] = [b[0] - a[0], b[1] - a[1]]
    const long = dx * dx + dy * dy
    const t = long === 0 ? 0 : Math.max(0, Math.min(1, -(a[0] * dx + a[1] * dy) / long))
    return Math.hypot(a[0] + t * dx, a[1] + t * dy)
  }
  const pieces = (place.lines ?? []).flatMap((line) => line.slice(1).map((p, i) => toPiece(flat(line[i]!), flat(p))))
  return pieces.length ? Math.min(...pieces) : Math.hypot(...flat([place.lat, place.lon]))
}

/** "0.4 miles from your home". A street address is placed along its street, so a tenth is as fine as we say. */
export function fromHome(miles: number): string {
  if (miles < 0.1) return 'less than a tenth of a mile from your home'
  const said = miles.toFixed(1)
  return `${said} ${said === '1.0' ? 'mile' : 'miles'} from your home`
}
