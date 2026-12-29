import type { MapSite } from './siteMarkers'

/**
 * What a data center site's record knows, as plain lines for its card (#2663). A field the record doesn't hold (null,
 * blank, zero) yields no line at all: never a blank, a zero or a stand-in.
 */
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** "2026-10-30" -> "30 Oct 2026"; null for anything that isn't an ISO date. */
export function formatSiteDate(iso: string | null | undefined): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
  if (!m) return null
  const mon = Number(m[2])
  if (mon < 1 || mon > 12) return null
  return `${Number(m[3])} ${MONTHS[mon - 1]} ${m[1]}`
}

const WORDS: Record<string, string> = { operating: 'operating', under_construction: 'under construction', planned: 'planned', cancelled: 'cancelled' }

/** "planned as of 30 Oct 2026"; just "planned" when the record has no date; null with no status. */
export function statusLine(status: string | null | undefined, asOf: string | null | undefined): string | null {
  if (!status) return null
  const words = WORDS[status] ?? status
  const d = formatSiteDate(asOf)
  return d ? `${words} as of ${d}` : words
}

const mw = (n: number | null | undefined) => (typeof n === 'number' && Number.isFinite(n) && n > 0 ? `${Number(n.toFixed(1)).toLocaleString('en-US')} MW` : null)

/** Capacity lines, only the ones the record gives: "120 MW planned", "40 MW operating". */
export function capacityLines(planned: number | null | undefined, operational: number | null | undefined): string[] {
  const p = mw(planned)
  const o = mw(operational)
  return [o ? `${o} operating` : null, p ? `${p} planned` : null].filter((x): x is string => !!x)
}

export function sourcesLine(count: number | null | undefined): string | null {
  if (typeof count !== 'number' || !Number.isInteger(count) || count < 1) return null
  return `Reported by ${count} ${count === 1 ? 'source' : 'sources'}`
}

export function isApproximate(precision: string | null | undefined): boolean {
  return (precision ?? '').trim().toLowerCase() === 'approximate'
}

export const APPROXIMATE_LINE = 'Location is approximate'

/**
 * #3482: the site's address as a line. A source's own address shows as is; one looked up once from the site's point
 * (the registry gives none) is the nearest street, so it reads "Near Industrial Avenue, Janesville". None → null.
 */
export function siteAddressLine(address: string | null | undefined, approximate: boolean | null | undefined): string | null {
  const a = (address ?? '').trim()
  if (!a) return null
  return approximate ? `Near ${a}` : a
}

/** #3482: the credit a looked-up address carries: OpenStreetMap's (ODbL) or USA Structures' (CC BY 4.0); else null. */
export function addressCreditLine(source: string | null | undefined): string | null {
  if (source === 'nominatim_reverse') return 'Address: © OpenStreetMap contributors (ODbL)'
  if (source === 'usa_structures_building') return 'Address: USA Structures, Oak Ridge National Laboratory and FEMA (CC BY 4.0)'
  return null
}

/** County as the record gives it, with "County" added when the registry gave the bare name. */
export function countyLine(county: string | null | undefined): string | null {
  const c = (county ?? '').trim()
  if (!c) return null
  return /\b(county|parish|borough|census area|municipality)$/i.test(c) ? c : `${c} County`
}

/**
 * One line under the outline, saying how the building was matched. An operating site's outline is the building at the
 * point; for a planned, under-construction or cancelled site the building is whatever stands there today, so the line
 * never calls it the data center.
 */
export function outlineLine(status: string | null | undefined, method: string, distanceM: number | null | undefined): string {
  const built = status === 'operating'
  const far = typeof distanceM === 'number' && Number.isFinite(distanceM) ? Math.round(distanceM) : null
  if (method === 'contains_point') return built ? 'The building at this point' : 'The building on this spot today'
  if (method === 'nearest') {
    if (far == null) return built ? 'Nearest mapped building to the reported point' : 'Nearest mapped building today'
    return built ? `Nearest mapped building, ${far} m from the reported point` : `Nearest mapped building today, ${far} m away`
  }
  if (far == null) return built ? 'Nearest large building to the reported point' : 'Nearest large building today'
  return built ? `Nearest large building, ${far} m from the reported point` : `Nearest large building today, ${far} m away`
}

/**
 * #2815: the matched building's size, from USA Structures, as plain lines. Rounded ("About"), because the outline is
 * traced from imagery; a value that's missing, zero or not a number gives no line.
 */
export function buildingFactLines(squareFeet: number | null | undefined, heightM: number | null | undefined): string[] {
  const ok = (n: number | null | undefined): n is number => typeof n === 'number' && Number.isFinite(n) && n > 0
  const out: string[] = []
  if (ok(squareFeet)) {
    const step = squareFeet >= 100_000 ? 1000 : 100
    out.push(`About ${(Math.round(squareFeet / step) * step).toLocaleString('en-US')} sq ft`)
  }
  if (ok(heightM)) out.push(`About ${Math.round(heightM)} m (${Math.round(heightM * 3.28084)} ft) tall`)
  return out
}

export const OUTLINE_CREDIT = 'Outline: USA Structures, Oak Ridge National Laboratory and FEMA (CC BY 4.0)'
export const OSM_OUTLINE_CREDIT = 'Outline: © OpenStreetMap contributors (ODbL)'
export const STREET_OUTLINES_CREDIT =
  'Outlines: USA Structures, Oak Ridge National Laboratory and FEMA (CC BY 4.0); © OpenStreetMap contributors (ODbL)'

/** Credit line matching the served building outline's attribution/license (#2642). */
export function outlineCreditLine(attribution?: string | null, license?: string | null): string {
  if ((attribution ?? '').toLowerCase().includes('openstreetmap') || (license ?? '').trim().toUpperCase() === 'ODBL') {
    return OSM_OUTLINE_CREDIT
  }
  return OUTLINE_CREDIT
}

export type SiteFacts = Pick<MapSite, 'county' | 'statusAsOf' | 'capacityMwPlanned' | 'capacityMwOperational' | 'sourceCount' | 'coordinatePrecision'>
