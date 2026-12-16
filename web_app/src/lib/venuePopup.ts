/** Popup content for one place on the Venues and parks layer (#3978): its name, kind, town and OpenStreetMap link. A
 *  value the source doesn't give is left out, never filled in. A meeting count isn't served yet, so none is shown. */

import type { LocationPoint } from '../api/entertainmentLocations'
import { escapeHtml } from './mapPopup'

/** Only an http(s) link is kept (the API already filters; this holds if it ever doesn't). */
const safeUrl = (u: string | null): string | null => (u && /^https?:\/\//i.test(u) ? u : null)

export function venuePlace(p: Pick<LocationPoint, 'town' | 'state_code'>): string {
  return [p.town, p.state_code].filter(Boolean).join(', ')
}

export function venuePopupHtml(p: LocationPoint): string {
  const url = safeUrl(p.source_url)
  const where = venuePlace(p)
  return (
    `<div class="venue-popup"><div style="font-weight:700">${escapeHtml(p.name)}</div>` +
    `<div>${escapeHtml(p.kind_label)}</div>` +
    (where ? `<div>${escapeHtml(where)}</div>` : '') +
    (url ? `<div><a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">OpenStreetMap</a></div>` : '') +
    `</div>`
  )
}
