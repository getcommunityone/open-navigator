// Who spoke on the same decisions in one meeting (#5623), kept pure so it is tested: the circles, the lines between them, where
// each circle goes and what the picture's title says. A line is counted from the decisions' own records. It is never a vote:
// the record hardly ever says how each person voted.
import type { Moment } from '../api/reelMap'
import { byOfficial, type OfficialMoments } from './reelMap'

/** More circles than this don't fit a phone with their names. The rest are listed. */
export const MOST_CIRCLES = 9

export interface WebPerson extends OfficialMoments {
  key: string
  name: string
}
export interface WebOffice extends OfficialMoments {
  key: string
}
export interface Tie {
  key: string
  a: WebPerson
  b: WebPerson
  /** The decisions both spoke on. */
  moments: Moment[]
}
export interface OfficialWeb {
  /** The people drawn, in the order they go around the ring. */
  ring: WebPerson[]
  /** Named people there was no room to draw. */
  more: WebPerson[]
  /** Offices with no name we can rely on. One can stand for several people, so none is drawn. */
  offices: WebOffice[]
  ties: Tie[]
  /** How many decisions two or more of the people named spoke on. */
  shared: number
}

const keyOf = (p: Pick<OfficialMoments, 'name' | 'role'>): string => `${p.name ?? ''}|${p.role}`
/** Who sits at the top of the ring: the one who leads the meeting, when there is one. */
const LEADS = ['Mayor', 'Council president', 'Chair', 'Deputy mayor', 'Vice mayor', 'Mayor pro tem', 'Vice chair']

export function officialWeb(all: readonly Moment[]): OfficialWeb {
  const everyone = byOfficial(all).map((p) => ({ ...p, key: keyOf(p) }))
  const people = everyone.filter((p): p is WebPerson => p.name !== null)
  const drawn = people.slice(0, MOST_CIRCLES)
  const ties: Tie[] = []
  drawn.forEach((a, i) => {
    const on = new Set(a.moments)
    for (const b of drawn.slice(i + 1)) {
      const moments = b.moments.filter((m) => on.has(m))
      if (moments.length > 0) ties.push({ key: `${a.key}~${b.key}`, a, b, moments })
    }
  })
  const shared = all.filter((m) => (m.officials ?? []).filter((o) => o.name).length > 1).length
  return { ring: seat(drawn, ties), more: people.slice(MOST_CIRCLES), offices: everyone.filter((p) => p.name === null), ties, shared }
}

/** Around the ring from the one who leads, each next to the person they share most decisions with, so fewer lines cross. */
function seat(people: readonly WebPerson[], ties: readonly Tie[]): WebPerson[] {
  const rank = (p: WebPerson) => {
    const i = LEADS.indexOf(p.role)
    return i < 0 ? LEADS.length : i
  }
  const left = [...people].sort((a, b) => rank(a) - rank(b))
  const weight = (a: WebPerson, b: WebPerson) => ties.find((t) => (t.a === a && t.b === b) || (t.a === b && t.b === a))?.moments.length ?? 0
  const ring = left.splice(0, 1)
  while (left.length > 0) {
    const last = ring[ring.length - 1]!
    const next = left.reduce((best, p) => (weight(last, p) > weight(last, best) ? p : best))
    ring.push(...left.splice(left.indexOf(next), 1))
  }
  return ring
}

export interface Spot {
  /** Per cent of the box, 0 to 100. */
  x: number
  y: number
}

/** Where circle `i` of `n` goes: evenly around an oval from the top; two sit side by side. The same meeting always looks the same. */
export function spot(i: number, n: number): Spot {
  const turn = n === 2 ? Math.PI * (1 + i) : (2 * Math.PI * i) / n - Math.PI / 2
  const at = (v: number) => Math.round((50 + 50 * v) * 100) / 100
  return { x: at(Math.cos(turn)), y: at(Math.sin(turn)) }
}

/** A point on the way from one circle to another: where a line's number goes. */
export function between(from: Spot, to: Spot, share: number): Spot {
  return { x: from.x + (to.x - from.x) * share, y: from.y + (to.y - from.y) * share }
}

/** Whether a number at `at` clears every circle and its words, in a picture as narrow as a phone's: `width` by `height` pixels. */
export function hasRoom(at: Spot, circles: readonly (Spot & { size: number })[], width: number, height: number): boolean {
  const half = 14
  return circles.every((c) => {
    const [dx, dy] = [((at.x - c.x) / 100) * width, ((at.y - c.y) / 100) * height]
    const words = wordsAbove(c.y, circles.length) ? -dy : dy
    const onCircle = Math.hypot(dx, dy) < c.size / 2 + half
    const onWords = Math.abs(dx) < 44 + half && words > 0 && words < c.size / 2 + 42 + half
    return !onCircle && !onWords
  })
}

/** The words go on the outside of the ring, off the lines. */
export const wordsAbove = (y: number, people: number): boolean => y < 40 && people > 2

/** A circle's width in pixels: its area follows the decisions the person spoke on, and it is never too small for a finger. */
export function circleSize(count: number, most: number, people: number): number {
  const biggest = people > 6 ? 54 : 64
  return Math.round(Math.max(44, biggest * Math.sqrt(count / Math.max(1, most))))
}

/** A line's width in pixels against the thickest one; thinner overall when there are many. */
export function lineWidth(count: number, most: number, lines: number): number {
  const thickest = most <= 1 ? 2.5 : lines > 12 ? 5 : 8
  return Math.round(Math.max(1.5, (thickest * count) / Math.max(1, most)) * 10) / 10
}

/** "Test" for Ann B. Test Jr., and a surname as heard as it is. */
export function shortName(p: Pick<WebPerson, 'name' | 'heard'>): string {
  if (p.heard) return p.name
  const words = p.name.split(/\s+/).filter((w) => !/^(jr|sr|ii|iii|iv)\.?,?$/i.test(w))
  return (words[words.length - 1] ?? p.name).replace(/,$/, '')
}

/** "Council president Test" for a surname as heard; "Ann Test" for a name on the town's list. */
export const fullName = (p: Pick<WebPerson, 'name' | 'heard' | 'role'>): string => (p.heard ? `${p.role} ${p.name}` : p.name)

const SHORT_ROLE: Record<string, string> = {
  'Council member': 'Council',
  'Select board member': 'Select board',
  'Council president': 'President',
  'Town administrator': 'Administrator',
  'City administrator': 'Administrator',
  'County administrator': 'Administrator',
  'County manager': 'Manager',
  'County attorney': 'Attorney',
}
/** The office in one or two short words, for under a circle. */
export const shortRole = (role: string): string => SHORT_ROLE[role] ?? role

export const decisions = (n: number): string => `${n.toLocaleString('en-US')} ${n === 1 ? 'decision' : 'decisions'}`

/** What the picture shows, from its own counts. A pair is named only when no other pair spoke together as often. */
export function webTitle(web: OfficialWeb, total: number): string {
  const n = web.ring.length + web.more.length
  const [first, second] = [...web.ties].sort((a, b) => b.moments.length - a.moments.length)
  if (!first) return `${n} officials spoke, no two on the same decision`
  if (total === 1) return `${n} officials spoke on this decision`
  if (n === 2) {
    const both = first.moments.length
    return `${shortName(first.a)} and ${shortName(first.b)} ${both === total ? `spoke on the same ${total} decisions` : `both spoke on ${both} of ${total} decisions`}`
  }
  if (first.moments.length > 1 && first.moments.length > (second?.moments.length ?? 0)) {
    return `${shortName(first.a)} and ${shortName(first.b)} spoke on the most decisions together: ${first.moments.length} of ${total}`
  }
  if (web.shared === total) return `${n} officials spoke, at least two on each of these ${total} decisions`
  return `${n} officials spoke, at least two on ${web.shared} of ${total} decisions`
}
