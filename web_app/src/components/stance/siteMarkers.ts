import type { LegendItem } from '../chart/ChartFrame'

/**
 * Data center sites on a topic's state map (#2212, owner 2026-12-06): where public comment is too thin to colour the map,
 * the sites we hold (US Data Center Registry, Epoch AI; `GET /api/data-centers/sites`) still show where data centers are.
 * Diamonds, so they never read as a town's circle or a school district's square. One dark ink in three fills, so the
 * marks never read as a side's teal or red: operating filled, under construction grey, planned outlined. Cancelled sites and sites with no coordinates are not drawn.
 */
export type SiteStatus = 'operating' | 'under_construction' | 'planned'

export interface MapSite {
  id: string
  name: string
  status: string | null
  latitude: number | null
  longitude: number | null
  operator: string | null
  sourceName: string | null
  license: string | null
}

export const SITE_INK = '#1e293b'

/** A `/api/data-centers/site-points` item as a map site (#2233). */
export function toMapSite(p: { id: string; name: string; status: string; latitude: number; longitude: number; operator?: string | null; source_name?: string | null; license?: string | null }): MapSite {
  return { id: p.id, name: p.name, status: p.status, latitude: p.latitude, longitude: p.longitude, operator: p.operator ?? null, sourceName: p.source_name ?? null, license: p.license ?? null }
}

export const SITE_STYLE: Record<SiteStatus, { fill: string; stroke: string; shape: 'diamond' | 'diamond-outline'; words: string }> = {
  operating: { fill: SITE_INK, stroke: '#ffffff', shape: 'diamond', words: 'operating' },
  under_construction: { fill: '#64748b', stroke: '#ffffff', shape: 'diamond', words: 'under construction' },
  planned: { fill: '#ffffff', stroke: SITE_INK, shape: 'diamond-outline', words: 'planned' },
}

const ORDER: SiteStatus[] = ['operating', 'under_construction', 'planned']

const isDrawn = (status: string | null): status is SiteStatus => status != null && status in SITE_STYLE

export function drawableSites(sites: readonly MapSite[]): (MapSite & { status: SiteStatus; latitude: number; longitude: number })[] {
  return sites.filter((s): s is MapSite & { status: SiteStatus; latitude: number; longitude: number } => isDrawn(s.status) && s.latitude != null && s.longitude != null)
}

/** One key row per status drawn, with its count. */
export function siteKey(sites: readonly MapSite[]): LegendItem[] {
  return ORDER.flatMap((st) => {
    const n = sites.filter((s) => s.status === st).length
    if (n === 0) return []
    const style = SITE_STYLE[st]
    return [{ key: `site-${st}`, label: `Data center site, ${style.words} (${n})`, color: style.shape === 'diamond-outline' ? style.stroke : style.fill, shape: style.shape }]
  })
}

/** The sources and licences of the sites drawn, for the credit line (CC BY 4.0 asks for attribution). The registry's terms
 *  also ask to credit Compute Atlas for its base data (citations.md). */
export function siteCredit(sites: readonly MapSite[]): string | null {
  const names = [...new Set(sites.map((s) => s.sourceName).filter((n): n is string => !!n))].sort().map((n) => (/suedatacenters/i.test(n) ? `${n}, base data Compute Atlas` : n))
  if (names.length === 0) return null
  const lic = [...new Set(sites.map((s) => s.license).filter((l): l is string => !!l))].sort()
  return `Sites: ${names.join('; ')}.${lic.length ? ` ${lic.join('; ')}.` : ''}`
}

export function siteTitle(s: MapSite): string {
  const words = isDrawn(s.status) ? SITE_STYLE[s.status].words : (s.status ?? 'status unknown')
  return [s.name, s.operator, `${words} data center site`].filter(Boolean).join(' · ')
}
