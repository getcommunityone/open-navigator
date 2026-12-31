// The Topic map of Reels (#5525), kept pure so it is tested: which tab is open, and one meeting's clips by place, official
// and theme. Everything is counted from the clips themselves; nothing is estimated and no vote is worked out.
import type { Moment, ReelsOverview, TownCount } from '../api/reelMap'
import { formatDateOnly } from '../lib/dates'
import { themeLabel } from '../lib/themeLabel'

export const MAP_TABS = ['map', 'officials', 'topics', 'timeline'] as const
export type MapTab = (typeof MAP_TABS)[number]
export const MAP_TAB_LABEL: Record<MapTab, string> = { map: 'Map', officials: 'Officials', topics: 'Topics', timeline: 'Timeline' }

/** The open tab from `?map=`; null when the map is closed. An unknown value opens the first tab. */
export function readMapTab(value: string | null): MapTab | null {
  if (value === null) return null
  return MAP_TABS.find((t) => t === value) ?? 'map'
}

export const moments = (n: number): string => `${n.toLocaleString('en-US')} ${n === 1 ? 'moment' : 'moments'}`

const MONTH = { month: 'short', year: 'numeric' } as const

/** "163 clips from 99 meetings, Jan 2025 to Dec 2026" (#5710): how much the list holds, and of when. */
export function clipsHeld({ total, meetings, first_date, latest_date }: Pick<ReelsOverview, 'total' | 'meetings' | 'first_date' | 'latest_date'>): string {
  const n = (count: number, one: string) => `${count.toLocaleString('en-US')} ${count === 1 ? one : `${one}s`}`
  const [first, last] = [first_date, latest_date].map((d) => formatDateOnly(d, MONTH))
  const when = first && last && first !== last ? `${first} to ${last}` : (last ?? first)
  return `${n(total, 'clip')} from ${n(meetings, 'meeting')}${when ? `, ${when}` : ''}`
}

export interface MeetingClips {
  id: number
  date: string | null
  body: string | null
  moments: Moment[]
}
/** A town's clips by meeting, in the order given. A clip with no meeting page is in none. */
export function byMeeting(all: readonly Moment[]): MeetingClips[] {
  const meetings = new Map<number, MeetingClips>()
  for (const m of all) {
    const id = m.event_meeting_id
    if (id == null) continue
    const one = meetings.get(id) ?? { id, date: m.meeting_date ?? null, body: m.body_name ?? null, moments: [] }
    one.moments.push(m)
    meetings.set(id, one)
  }
  return [...meetings.values()]
}

export interface MapPin {
  /** The number on the pin and on its row. */
  n: number
  label: string
  latitude: number
  longitude: number
  moments: Moment[]
}
export interface PlacedMoments {
  /** One pin for each address with coordinates, in the order it came up. */
  pins: MapPin[]
  /** Addresses the record names that we can't put on the map. */
  unmapped: Moment[]
  /** Clips with no address on record. */
  others: Moment[]
}

export function byPlace(all: readonly Moment[]): PlacedMoments {
  const pins = new Map<string, MapPin>()
  const unmapped: Moment[] = []
  const others: Moment[] = []
  for (const m of all) {
    if (!m.place) others.push(m)
    else if (m.place.latitude == null || m.place.longitude == null) unmapped.push(m)
    else {
      // "20 Elm St" and "20 Elm Street" are one point, so they share a pin.
      const key = `${m.place.latitude.toFixed(5)},${m.place.longitude.toFixed(5)}`
      const pin = pins.get(key)
      if (pin) pin.moments.push(m)
      else pins.set(key, { n: pins.size + 1, label: m.place.label, latitude: m.place.latitude, longitude: m.place.longitude, moments: [m] })
    }
  }
  return { pins: [...pins.values()], unmapped, others }
}

export interface OfficialMoments {
  /** As the town's list spells it, or the surname as heard; null for an office with no name we can rely on. */
  name: string | null
  role: string
  /** The name is as heard in the meeting: its spelling may be wrong. */
  heard: boolean
  moments: Moment[]
}

/** The officials the clips' records name: people first, then the offices with no name, the one with most clips first. */
export function byOfficial(all: readonly Moment[]): OfficialMoments[] {
  const people = new Map<string, OfficialMoments>()
  for (const m of all) {
    for (const { name = null, role, heard } of m.officials ?? []) {
      const key = `${name ?? ''}|${role}`
      const person = people.get(key) ?? { name, role, heard: Boolean(name && heard), moments: [] }
      person.moments.push(m)
      people.set(key, person)
    }
  }
  return [...people.values()].sort(
    (a, b) => Number(!a.name) - Number(!b.name) || b.moments.length - a.moments.length || (a.name ?? a.role).localeCompare(b.name ?? b.role),
  )
}

export interface ThemeMoments {
  /** The theme as the record has it, which the API filters by. */
  theme: string
  label: string
  moments: Moment[]
}

/** The meeting's themes, the one with most clips first. A clip with no theme on record is in none. */
export function byTheme(all: readonly Moment[]): ThemeMoments[] {
  const themes = new Map<string, ThemeMoments>()
  for (const m of all) {
    const label = themeLabel(m.theme)
    if (!label || !m.theme) continue
    const t = themes.get(m.theme) ?? { theme: m.theme, label, moments: [] }
    t.moments.push(m)
    themes.set(m.theme, t)
  }
  return [...themes.values()].sort((a, b) => b.moments.length - a.moments.length || a.label.localeCompare(b.label))
}

export interface StateClips {
  code: string
  name: string
  count: number
}

/** The states with clips by name, each with its places' clips added up: the number `GET /api/reels?state=` answers with. */
export function byState(towns: readonly Pick<TownCount, 'state' | 'state_code' | 'moments'>[]): StateClips[] {
  const states = new Map<string, StateClips>()
  for (const t of towns) {
    if (!t.state_code || !t.state) continue
    const s = states.get(t.state_code) ?? { code: t.state_code, name: t.state, count: 0 }
    s.count += t.moments
    states.set(t.state_code, s)
  }
  return [...states.values()].sort((a, b) => a.name.localeCompare(b.name))
}

// Only a decision has a theme, so these aren't all of the clips (#5710).
const decided = (n: number) => `${n.toLocaleString('en-US')} ${n === 1 ? 'decision' : 'decisions'}`

/** What the theme circles show: the one theme with the most clips, or a plain count when two or more tie. */
export function themesTitle(counts: readonly { label: string; count: number }[], total: number, topics = counts.length): string {
  const [first, second] = counts
  if (!first) return 'No topics on record'
  if (!second) return `${first.label}: ${decided(first.count)}`
  if (first.count === second.count) return `${topics} topics in ${decided(total)}`
  return `${first.label} has the most: ${first.count.toLocaleString('en-US')} of ${decided(total)}`
}

/** A circle's width in pixels: its area follows the count, between a size that takes a finger and one that fits a phone. */
export function bubbleSize(count: number, most: number, min = 48, max = 104): number {
  if (count <= 0 || most <= 0) return min
  return Math.round(Math.max(min, max * Math.sqrt(count / most)))
}

/** "WM" for Walt Maddox. */
export function initials(name: string): string {
  const words = name.split(/\s+/).filter((w) => /^\p{L}/u.test(w) && !/^(jr|sr|dr|mr|mrs|ms)\.?$/i.test(w))
  const [first, last] = [words[0], words.length > 1 ? words[words.length - 1] : undefined]
  return `${first?.[0] ?? ''}${last?.[0] ?? ''}`.toUpperCase()
}

/** How far back the All meetings view of the Topic map goes. `said` is what a title adds. */
export const WHENS = [
  { value: 'any', label: 'Any date', said: '', days: 0 },
  { value: 'month', label: 'Past 30 days', said: 'past 30 days', days: 30 },
  { value: 'quarter', label: 'Past 3 months', said: 'past 3 months', days: 91 },
  { value: 'year', label: 'Past 12 months', said: 'past 12 months', days: 365 },
] as const

export type When = (typeof WHENS)[number]['value']

export const whenSaid = (when: When): string => WHENS.find((w) => w.value === when)!.said

/** The first meeting date a choice keeps, as YYYY-MM-DD on the reader's calendar; undefined for any date. */
export function sinceFor(when: When, today = new Date()): string | undefined {
  const { days } = WHENS.find((w) => w.value === when)!
  if (!days) return undefined
  const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - days)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
