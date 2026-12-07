// Conferences on a topic (#2189): the story screen's availability, headline, dates and map pins.
import type { Conference, TopicConferencesResponse } from '../api/topicConferences'

type LoadState = 'loading' | 'error' | 'ready'

const fmt = (n: number) => n.toLocaleString('en-US')
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

function parts(iso: string): [number, number, number] {
  const [y, m, d] = iso.split('-').map(Number)
  return [y, m - 1, d]
}

/** "Dec 8, 2026", "Dec 9 to 10, 2026", "Aug 30 to Sep 1, 2027"; read as calendar dates, never shifted by time zone. */
export function conferenceDates(c: Pick<Conference, 'start_date' | 'end_date'>): string {
  if (!c.start_date) return 'Date not set'
  const [y1, m1, d1] = parts(c.start_date)
  const one = `${MONTHS[m1]} ${d1}, ${y1}`
  if (!c.end_date || c.end_date === c.start_date) return one
  const [y2, m2, d2] = parts(c.end_date)
  if (y1 !== y2) return `${MONTHS[m1]} ${d1}, ${y1} to ${MONTHS[m2]} ${d2}, ${y2}`
  if (m1 === m2) return `${MONTHS[m1]} ${d1} to ${d2}, ${y1}`
  return `${MONTHS[m1]} ${d1} to ${MONTHS[m2]} ${d2}, ${y1}`
}

export const conferencePlace = (c: Pick<Conference, 'city' | 'state_code' | 'state'>): string =>
  c.city ? `${c.city}, ${c.state_code ?? ''}`.replace(/, $/, '') : (c.state ?? c.state_code ?? 'Place not posted')

export interface ConferenceCity {
  key: string
  label: string
  latitude: number
  longitude: number
  conferences: Conference[]
}

/** One pin per city, in the order the list has them (soonest first); conferences without coordinates are left off. */
export function conferenceCities(list: Conference[]): ConferenceCity[] {
  const byKey = new Map<string, ConferenceCity>()
  for (const c of list) {
    if (c.latitude == null || c.longitude == null) continue
    const key = `${c.city ?? ''}|${c.state_code ?? ''}`
    const pin = byKey.get(key) ?? { key, label: conferencePlace(c), latitude: c.latitude, longitude: c.longitude, conferences: [] }
    pin.conferences.push(c)
    byKey.set(key, pin)
  }
  return [...byKey.values()]
}

export function conferencesAvailability(load: LoadState, data?: TopicConferencesResponse | null): 'loading' | 'error' | 'ready' | 'empty' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false || (data.total ?? 0) <= 0) return 'empty'
  return 'ready'
}

export function conferencesHeadline(d: TopicConferencesResponse | undefined, stateName: string | null): string {
  if (!d || d.total <= 0) return 'Homelessness and housing conferences.'
  const n = d.total
  const what = `${fmt(n)} homelessness and housing ${n === 1 ? 'conference is' : 'conferences are'} coming up`
  const where = stateName ? ` in ${stateName} or nationally` : ''
  const next = d.conferences[0]
  const soon = next ? `, the next on ${conferenceDates({ start_date: next.start_date, end_date: null })} in ${conferencePlace(next)}` : ''
  return `${what}${where}${soon}.`
}
