/** Popup content for one USGS station (#4220): name, address, the date USGS updated it, directions and the 911 line, each
 *  escaped. A field the source leaves empty is left out, never filled in. The source has no phone numbers, so none is shown. */

import type { StationPoint } from '../api/publicSafetyStations'
import { googleDirectionsUrl } from '../components/stance/siteLinks'
import { escapeHtml } from './mapPopup'

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

/** "March 5, 2024" from an ISO date, read as written (no time zone shift); null when it isn't a date. */
export function usgsDate(iso: string | null | undefined): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
  if (!m) return null
  const month = MONTHS[Number(m[2]) - 1]
  return month ? `${month} ${Number(m[3])}, ${m[1]}` : null
}

/** "123 Main St, Tuscaloosa, AL 35401": only the parts the record has. */
export function stationPlace(p: Pick<StationPoint, 'address' | 'city' | 'state_code' | 'zip'>): string {
  return [p.address, p.city, [p.state_code, p.zip].filter(Boolean).join(' ')].filter((x): x is string => Boolean(x && x.trim())).join(', ')
}

export const EMERGENCY_LINE = 'In an emergency, call 911.'

export function stationPopupHtml(p: StationPoint): string {
  const place = stationPlace(p)
  const date = usgsDate(p.source_updated_on)
  const directions = googleDirectionsUrl(p.lat, p.lon)
  return (
    `<div class="station-popup"><div style="font-weight:700">${escapeHtml(p.name)}</div>` +
    (place ? `<div>${escapeHtml(place)}</div>` : '') +
    (date ? `<div>Updated by USGS on ${escapeHtml(date)}</div>` : '') +
    (directions ? `<div><a href="${escapeHtml(directions)}" target="_blank" rel="noopener noreferrer">Directions ↗</a></div>` : '') +
    `<div>${EMERGENCY_LINE}</div></div>`
  )
}
