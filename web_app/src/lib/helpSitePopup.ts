/** The details a job center or shelter pin opens on the street map: what the source holds, each field escaped. A field
 *  the source leaves empty is left out, never filled in. */

import { safeUrl } from '../api/homelessResources'
import { OSM_COPYRIGHT_URL, OSM_GEOCODING_CREDIT, type MapSite } from '../components/stance/siteMarkers'
import { googleDirectionsUrl } from '../components/stance/siteLinks'
import { escapeHtml } from './mapPopup'

/** A place people go to for help (a job center or a shelter), not a data center. */
export const isHelpSite = (s: Pick<MapSite, 'status'>): boolean => s.status === 'job_center' || s.status === 'shelter'

/** "101 Jackson Street, N.E., Atlanta, GA 30312": the city is added only where the address doesn't have it already. */
export function helpSiteAddress(s: Pick<MapSite, 'address' | 'city'>): string {
  const [address, city] = [s.address?.trim() ?? '', s.city?.trim() ?? '']
  if (!address || !city) return address || city
  const parts = address.toLowerCase().split(',').map((p) => p.trim())
  return parts.slice(1).includes(city.toLowerCase()) ? address : `${address}, ${city}`
}

const link = (href: string, text: string) => `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(text)}</a>`

export function helpSitePopupHtml(s: MapSite): string {
  const kind = s.status === 'job_center' ? s.operator ?? 'Job center' : 'Shelter'
  const place = helpSiteAddress(s)
  const tel = s.phone?.replace(/[^0-9+]/g, '')
  const website = safeUrl(s.websiteUrl)
  const directions = googleDirectionsUrl(s.latitude, s.longitude)
  const source = safeUrl(s.sourceUrl)
  // A shelter's `sourceName` is our short code for it ("gov_open_data"); its attribution is the source's own name.
  const sourceText = s.attribution?.trim() || (s.sourceName ? `Source: ${s.sourceName}` : source ? 'Source' : '')
  const credit = [
    sourceText && (source ? link(source, sourceText) : escapeHtml(sourceText)),
    s.geocodeSource === 'nominatim' ? link(OSM_COPYRIGHT_URL, OSM_GEOCODING_CREDIT) : '',
  ].filter(Boolean)
  const actions = [website && link(website, 'Website ↗'), directions && link(directions, 'Directions ↗')].filter(Boolean)
  const row = (html: string) => (html ? `<div style="margin-top:4px">${html}</div>` : '')
  return (
    `<div class="help-site-popup" data-help-site="${escapeHtml(s.id)}" style="min-width:200px;font-size:13px;line-height:1.4">` +
    `<div style="font-weight:700;font-size:14px">${escapeHtml(s.name)}</div>` +
    `<div>${escapeHtml(kind)}</div>` +
    row(escapeHtml(place)) +
    row(s.phone ? (tel ? `<a href="tel:${escapeHtml(tel)}">${escapeHtml(s.phone)}</a>` : escapeHtml(s.phone)) : '') +
    row(actions.join(' · ')) +
    (credit.length ? `<div style="margin-top:6px;font-size:11px;color:#4b5563">${credit.join(' · ')}</div>` : '') +
    `</div>`
  )
}
