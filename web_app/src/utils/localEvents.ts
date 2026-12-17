// Dates and times for the event lists (#4223), as the source prints them: no time zone is applied.
import type { LocalEvent } from '../api/localEvents'

/** "Thursday, April 1, 2027" */
export function eventDay(iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
}

/** "19:00" → "7:00 PM"; anything else is shown as it came. */
export function clockLabel(time: string): string {
  const m = time.match(/^([01]\d|2[0-3]):([0-5]\d)$/)
  if (!m) return time
  const h = Number(m[1])
  return `${h % 12 || 12}:${m[2]} ${h < 12 ? 'AM' : 'PM'}`
}

const day = (iso: string) => new Date(iso).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })

/** "read on December 12, 2026", or the span when the calendars were read on different days. */
export function readOn(events: Pick<LocalEvent, 'fetched_at'>[]): string | null {
  const times = events.map((e) => e.fetched_at).filter((t) => !Number.isNaN(new Date(t).getTime())).sort((a, b) => +new Date(a) - +new Date(b))
  if (times.length === 0) return null
  const [first, last] = [day(times[0]!), day(times[times.length - 1]!)]
  return first === last ? `read on ${last}` : `read between ${first} and ${last}`
}

/** Only web links are drawn as links. */
export const isWebUrl = (url: string | null | undefined): url is string => /^https?:\/\//i.test(url ?? '')
