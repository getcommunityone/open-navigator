/** Popup content for one place on the Venues and parks layer (#3978): its name, kind, town and OpenStreetMap link, and,
 *  when the place matches a venue named in our meetings, how many meetings name it with a link to them (#4135). A value
 *  the source doesn't give is left out, never filled in: an unmatched place shows no count, never 0. */

import type { LocationPoint } from '../api/entertainmentLocations'
import { escapeHtml } from './mapPopup'

/** Only an http(s) link is kept (the API already filters; this holds if it ever doesn't). */
const safeUrl = (u: string | null): string | null => (u && /^https?:\/\//i.test(u) ? u : null)

export function venuePlace(p: Pick<LocationPoint, 'town' | 'state_code'>): string {
  return [p.town, p.state_code].filter(Boolean).join(', ')
}

/** "Named in 12 meetings": only for a matched place with at least one meeting; otherwise null (nothing shown). */
export function venueMeetingLine(p: Pick<LocationPoint, 'meeting_count'>): string | null {
  const n = p.meeting_count
  if (typeof n !== 'number' || !Number.isFinite(n) || n < 1) return null
  return `Named in ${n.toLocaleString('en-US')} ${n === 1 ? 'meeting' : 'meetings'}`
}

/** The meetings that name the place: a search for its name in its state. */
export function venueMeetingsHref(p: Pick<LocationPoint, 'name' | 'state_code'>): string {
  const q = new URLSearchParams({ q: p.name })
  if (p.state_code) q.set('state', p.state_code)
  return `/search?${q.toString()}`
}

export function venuePopupHtml(p: LocationPoint): string {
  const url = safeUrl(p.source_url)
  const where = venuePlace(p)
  const meetings = venueMeetingLine(p)
  return (
    `<div class="venue-popup"><div style="font-weight:700">${escapeHtml(p.name)}</div>` +
    `<div>${escapeHtml(p.kind_label)}</div>` +
    (where ? `<div>${escapeHtml(where)}</div>` : '') +
    (meetings ? `<div><a href="${escapeHtml(venueMeetingsHref(p))}">${escapeHtml(meetings)}</a></div>` : '') +
    (url ? `<div><a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">OpenStreetMap</a></div>` : '') +
    `</div>`
  )
}
